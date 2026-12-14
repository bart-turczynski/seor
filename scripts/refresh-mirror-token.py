#!/usr/bin/env python3
"""refresh-mirror-token.py - re-point GitLab push mirrors at the current GitHub token.

A GitLab push mirror stores its GitHub credential inside the mirror URL, so rotating
the token in 1Password changes nothing until every mirror's URL is rewritten. This
reads the token from 1Password, checks it can push to each mirrored GitHub repo, and
(only with --apply) replaces each mirror with a new one carrying the token. GitLab cannot
change a mirror's URL in place and rejects a second mirror for the same URL, so each
mirror is deleted and recreated with the same settings, then synced.

  MIRROR_GITHUB_TOKEN="$(op read "op://Dev/<item>/<field>")" \\
    scripts/refresh-mirror-token.py                  # DRY RUN: report only, change nothing
  ... scripts/refresh-mirror-token.py --apply        # replace every github.com push mirror
  ... scripts/refresh-mirror-token.py --apply seor   # only these projects
  ... scripts/refresh-mirror-token.py --only-failing # restrict to mirrors that last failed

The token is read from $MIRROR_GITHUB_TOKEN, or from the 1Password reference given with
--ref. The item name is deliberately not in this file (agent-workflow credentials rule).

Dry run touches nothing on GitLab or GitHub except read-only GETs. The token comes
the environment or `op read`, is sent to GitHub in an Authorization header and to GitLab
on stdin, and is never printed, logged or put on a command line. Mirror URLs are masked before display.

Per seor design/github-mirror.md §2.10 and §3: an empty token would be accepted by
GitLab and fail at the sync, so the token is checked non-empty and live against GitHub
first, the new mirror's stored URL is checked, and success means a finished sync.

Exit 0 when every selected mirror is (or would be) fine, 1 when any problem is found,
2 on a setup error.

Requires: glab (authenticated); op (signed in) only when --ref is used.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

USER = "bart-turczynski"
TOKEN_PREFIXES = ("github_pat_", "ghp_", "gho_")


def die(msg):
    print(f"refresh-mirror-token: {msg}", file=sys.stderr)
    sys.exit(2)


def glab(path, method="GET", body=None):
    """glab api call. Returns (parsed JSON or None, error text or None)."""
    cmd = ["glab", "api", path]
    if method != "GET":
        cmd += ["-X", method]
    if body is not None:
        cmd += ["--input", "-", "-H", "Content-Type: application/json"]
    try:
        out = subprocess.run(
            cmd, input=json.dumps(body) if body is not None else None,
            capture_output=True, text=True, timeout=90,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, type(e).__name__
    if out.returncode != 0:
        return None, (out.stderr or out.stdout).strip().splitlines()[0][:160] if (out.stderr or out.stdout).strip() else "failed"
    if not out.stdout.strip():
        return {}, None  # e.g. the sync endpoint answers with an empty body
    try:
        return json.loads(out.stdout), None
    except ValueError:
        return None, "non-JSON response"


def mask(url):
    return re.sub(r"//[^/@]*@", "//", url or "")


def slug_of(url):
    m = re.search(r"github\.com[:/]+([^/]+)/([^/]+?)(?:\.git)?/?$", mask(url))
    return f"{m.group(1)}/{m.group(2)}" if m else None


def read_token(ref):
    """The token from $MIRROR_GITHUB_TOKEN, else from `op read <ref>`. Never printed."""
    where = "$MIRROR_GITHUB_TOKEN"
    token = os.environ.get("MIRROR_GITHUB_TOKEN", "").strip()
    if not token and ref:
        if not shutil.which("op"):
            die("op not found on PATH")
        out = subprocess.run(["op", "read", ref], capture_output=True, text=True)
        token, where = out.stdout.strip(), ref
        if out.returncode != 0:
            # op's own error names the item, never the value.
            die(f"could not read {ref}: {(out.stderr or 'failed').strip()[:200]}")
    if not token:
        die("no token: set MIRROR_GITHUB_TOKEN (from `op read`) or pass --ref op://...")
    if not token.startswith(TOKEN_PREFIXES):
        die(f"value from {where} does not look like a GitHub token (prefix check)")
    return token


def github_push_access(token, slug):
    """True/False for push permission, None when GitHub could not be read."""
    req = urllib.request.Request(
        f"https://api.github.com/repos/{slug}",
        headers={"Authorization": f"Bearer {token}",
                 "Accept": "application/vnd.github+json",
                 "User-Agent": "refresh-mirror-token"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        return False if e.code in (401, 403, 404) else None
    except (OSError, ValueError):
        return None
    return bool((data.get("permissions") or {}).get("push"))


def list_projects(names):
    if names:
        return [f"{USER}/{n}" for n in names]
    paths, page = [], 1
    while True:
        batch, _ = glab(f"users/{USER}/projects?per_page=100&simple=true&page={page}")
        if not batch:
            break
        paths += [p["path_with_namespace"] for p in batch]
        if len(batch) < 100:
            break
        page += 1
    if not paths:
        die("no projects returned - is `glab auth status` green?")
    return paths


def collect(names, only_failing):
    """Every enabled github.com push mirror, as dicts."""
    found = []
    for path in list_projects(names):
        enc = path.replace("/", "%2F")
        mirrors, _ = glab(f"projects/{enc}/remote_mirrors")
        for m in mirrors or []:
            slug = slug_of(m.get("url", ""))
            if not slug or not m.get("enabled", True):
                continue
            if only_failing and not (m.get("update_status") == "failed" or m.get("last_error")):
                continue
            found.append({"project": path, "enc": enc, "id": m["id"], "slug": slug,
                          "only_protected": m.get("only_protected_branches", True),
                          "keep_divergent": m.get("keep_divergent_refs", False),
                          "status": m.get("update_status"), "error": m.get("last_error"),
                          "last_ok": m.get("last_successful_update_at")})
    return found


def wait_for_sync(enc, mid, seconds=75):
    """Poll until the mirror leaves the queue. Returns (status, error)."""
    deadline = time.time() + seconds
    status, error = None, None
    while time.time() < deadline:
        time.sleep(5)
        mirrors, _ = glab(f"projects/{enc}/remote_mirrors")
        cur = next((m for m in mirrors or [] if m["id"] == mid), None)
        if not cur:
            return "gone", None
        status, error = cur.get("update_status"), cur.get("last_error")
        if status in ("finished", "failed"):
            break
    return status, error


def main():
    ap = argparse.ArgumentParser(description="Re-point GitLab push mirrors at the current GitHub token.")
    ap.add_argument("projects", nargs="*", help="project names (default: every owned project with a github.com mirror)")
    ap.add_argument("--apply", action="store_true", help="really update the mirrors (default is a dry run)")
    ap.add_argument("--only-failing", action="store_true", help="only mirrors whose last sync failed")
    ap.add_argument("--ref", default=None, help="1Password reference to read when MIRROR_GITHUB_TOKEN is unset")
    args = ap.parse_args()

    if not shutil.which("glab"):
        die("glab not found on PATH")

    token = read_token(args.ref)
    mirrors = collect(args.projects, args.only_failing)
    if not mirrors:
        die("no github.com push mirrors found")

    mode = "APPLY" if args.apply else "DRY RUN (no changes)"
    print(f"refresh-mirror-token - {mode} - token ok ({len(token)} chars, "
          f"{token.split('_')[0]}_ prefix), {len(mirrors)} mirror(s)\n")

    problems = 0
    for m in mirrors:
        name = m["project"].split("/")[-1]
        access = github_push_access(token, m["slug"])
        state = m["status"] or "?"
        if m["error"]:
            state += " (" + m["error"].strip().splitlines()[0][:60] + ")"
        access_txt = {True: "push ok", False: "NO PUSH ACCESS", None: "github unreadable"}[access]
        line = f"{name:<16} {m['slug']:<34} now: {state:<60.60} token: {access_txt}"

        if access is not True:
            problems += 1
            print("  SKIP " + line)
            continue
        if not args.apply:
            print("  would replace " + line)
            continue

        # GitLab's PUT cannot change a mirror's URL (url is not an updatable attribute and
        # is silently ignored), and a second mirror for the same URL is rejected ("url has
        # already been taken"), so the mirror is deleted and recreated with the same
        # settings. The old credential is already rejected or about to be, so nothing
        # working is lost; the settings are printed if the recreate fails.
        settings = {"enabled": True, "auth_method": "password",
                    "only_protected_branches": m["only_protected"],
                    "keep_divergent_refs": m["keep_divergent"]}
        _, err = glab(f"projects/{m['enc']}/remote_mirrors/{m['id']}", "DELETE")
        if err:
            problems += 1
            print(f"  FAIL delete  {name}: mirror {m['id']}: {err}")
            continue
        new_url = f"https://{USER}:{token}@github.com/{m['slug']}.git"
        created, err = glab(f"projects/{m['enc']}/remote_mirrors", "POST", {"url": new_url, **settings})
        if err or not created or "id" not in created:
            problems += 1
            print(f"  FAIL CREATE  {name}: old mirror {m['id']} is DELETED and the new one was not created: "
                  f"{(err or 'no id returned').replace(token, '***')}\n"
                  f"       recreate {m['slug']} with {json.dumps(settings)}")
            continue
        new_id = created["id"]
        url = created.get("url", "")
        if not url.startswith("https://*****:*****@") or slug_of(url) != m["slug"]:
            problems += 1
            print(f"  FAIL readback {name}: new mirror {new_id} stored URL is {mask(url) or 'missing'}")
            continue
        glab(f"projects/{m['enc']}/remote_mirrors/{new_id}/sync", "POST")
        status, error = wait_for_sync(m["enc"], new_id)
        if status != "finished":
            problems += 1
            print(f"  FAIL synced? {name:<16} new mirror {new_id} status={status} {(error or '').strip()[:100]}")
            continue
        print(f"  replaced     {name:<16} {m['slug']}  (mirror {m['id']} -> {new_id}, synced)")

    print(f"\n{len(mirrors)} mirror(s), {problems} problem(s)" + ("" if args.apply else " - dry run, nothing changed"))
    if args.apply:
        print("Next: check-mirrors.py --deep (the fleet tripwire, ~/Projects/check-mirrors.py)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
