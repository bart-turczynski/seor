#!/usr/bin/env python3
r"""refresh-mirror-token.py - give GitLab push mirrors the current GitHub token.

A GitLab push mirror stores its GitHub credential inside the mirror URL, so rotating
the token in 1Password changes nothing until every mirror carries the new one. GitLab
cannot change a mirror's URL in place and rejects a second mirror for the same URL, so
each mirror is deleted and recreated with the same settings, then synced.

BEFORE --apply: GitHub Actions must be off on every mirrored repo (design/github-mirror.md
§2.2). The sync pushes whatever commits GitHub was behind on. This script does not check it.

  MIRROR_GITHUB_TOKEN="$(op read "op://Dev/<item>/<field>")" \
    scripts/refresh-mirror-token.py                  # DRY RUN: report only, change nothing
  ... scripts/refresh-mirror-token.py --apply        # replace every mirror it selects
  ... scripts/refresh-mirror-token.py --apply seor   # only these projects
  ... scripts/refresh-mirror-token.py --only-failing # only mirrors whose last sync failed
  scripts/refresh-mirror-token.py --self-test        # offline, no token needed

It selects the enabled github.com push mirrors of the projects in the user's own
namespace (not groups), and prints the disabled ones it leaves out. --only-failing is not
for a rotation, nor for finishing one that stopped: a mirror that has not synced since the
old token died still reads "finished". To finish a stopped run, name the projects on its
"not touched" line, and the failed one once it is sorted out.

The token comes from $MIRROR_GITHUB_TOKEN, or from the 1Password reference given with
--ref, never both. The item name is deliberately not in this file (agent-workflow
credentials rule). It is sent to GitHub in an Authorization header and to GitLab on
stdin, and is never printed, logged or put on a command line.

Everything is checked before anything is changed: every project's mirrors must be
readable, every mirror must be one this script can recreate, and GitHub must accept the
token for a push to every repo. One problem there and --apply changes nothing. After
that, the first mirror that fails stops the run. Each mirror's settings are printed
before it is deleted. A full run CANNOT see a mirror that was deleted and not recreated,
and neither can check-mirrors.py: recreate it by hand from the printed settings. Naming
the project does report it as missing.

Exit 0 when every selected mirror is (or would be) fine, 1 when any problem is found,
2 on a setup error.

Requires: glab (authenticated); op (signed in) only when --ref is used.
"""

import argparse
import base64
import contextlib
import io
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
CREATE_ATTEMPTS = 3


def die(msg):
    print(f"refresh-mirror-token: {msg}", file=sys.stderr)
    sys.exit(2)


def redact(text):
    """Text with URL credentials and anything token-shaped removed."""
    text = re.sub(r"//[^/@\s]*@", "//***@", text or "")
    return re.sub(r"(?:github_pat_|gh[a-z]_)\w+", "***", text)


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
        # Redact before cutting: a token cut in half would no longer match.
        lines = redact(out.stderr or out.stdout).strip().splitlines()
        return None, lines[0][:160] if lines else "failed"
    if not out.stdout.strip():
        return {}, None  # e.g. the sync endpoint answers with an empty body
    try:
        return json.loads(out.stdout), None
    except ValueError:
        return None, "non-JSON response"


def slug_of(url):
    m = re.search(r"github\.com[:/]+([^/]+)/([^/]+?)(?:\.git)?/?$", redact(url))
    return f"{m.group(1)}/{m.group(2)}" if m else None


def read_token(ref):
    """The token from $MIRROR_GITHUB_TOKEN or from `op read <ref>`. Never printed."""
    where = "$MIRROR_GITHUB_TOKEN"
    token = os.environ.get("MIRROR_GITHUB_TOKEN", "").strip()
    if token and ref:
        die("both MIRROR_GITHUB_TOKEN and --ref are set: unset one")
    if ref and not ref.startswith("op://"):
        die("--ref is not an op:// reference (value not shown)")
    if ref:
        if not shutil.which("op"):
            die("op not found on PATH")
        out = subprocess.run(["op", "read", ref], capture_output=True, text=True)
        token, where = out.stdout.strip(), ref
        if out.returncode != 0:
            # op's own error names the item, never the value.
            die(f"could not read {ref}: {redact(out.stderr or 'failed').strip()[:200]}")
    if not token:
        die("no token: set MIRROR_GITHUB_TOKEN (from `op read`) or pass --ref op://...")
    if not token.startswith(TOKEN_PREFIXES):
        die(f"value from {where} does not look like a GitHub token (prefix check)")
    return token


def github_push_access(token, slug):
    """True/False for push access, None when GitHub could not be read.

    Asks git's own push endpoint, which answers for the token. The REST API's
    `permissions.push` describes the user's role, so it can be true for a token without
    Contents write. This GET is only the ref advertisement; it writes nothing.
    """
    basic = base64.b64encode(f"{USER}:{token}".encode()).decode()
    req = urllib.request.Request(
        f"https://github.com/{slug}.git/info/refs?service=git-receive-pack",
        headers={"Authorization": f"Basic {basic}", "User-Agent": "git/refresh-mirror-token"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return b"service=git-receive-pack" in r.read(200)
    except urllib.error.HTTPError as e:
        return False if e.code in (401, 403, 404) else None
    except OSError:
        return None


def list_projects(names):
    if names:
        return [f"{USER}/{n}" for n in names]
    paths, page = [], 1
    while True:
        batch, err = glab(f"users/{USER}/projects?per_page=100&simple=true&page={page}")
        if err:
            die(f"could not list projects (page {page}): {err}")
        paths += [p["path_with_namespace"] for p in batch]
        if len(batch) < 100:
            break
        page += 1
    if not paths:
        die("no projects returned - is `glab auth status` green?")
    return paths


def list_mirrors(enc):
    return glab(f"projects/{enc}/remote_mirrors?per_page=100")


def collect(names, only_failing):
    """(selected github.com push mirrors as dicts, number of problems)."""
    found, problems = [], 0
    for path in list_projects(names):
        enc = path.replace("/", "%2F")
        mirrors, err = list_mirrors(enc)
        if err:
            problems += 1
            print(f"  FAIL read    {path}: {err}")
            continue
        on_github = [m for m in mirrors if slug_of(m.get("url", ""))]
        if names and not on_github:
            problems += 1
            print(f"  FAIL missing {path}: no github.com push mirror")
        for m in on_github:
            slug = slug_of(m["url"])
            if not m.get("enabled", True):
                print(f"  left out     {path}: mirror {m['id']} to {slug} is disabled")
                continue
            if only_failing and not (m.get("update_status") == "failed" or m.get("last_error")):
                continue
            if m.get("auth_method", "password") != "password" or m.get("mirror_branch_regex"):
                problems += 1
                print(f"  FAIL kind    {path}: mirror {m['id']} uses SSH or a branch regex; replace it by hand")
                continue
            found.append({"project": path, "enc": enc, "id": m["id"], "slug": slug,
                          "only_protected": m.get("only_protected_branches", True),
                          "keep_divergent": m.get("keep_divergent_refs", False),
                          "status": m.get("update_status"), "error": m.get("last_error")})
    return found, problems


def check_access(token, mirrors):
    """Print each mirror's state and the token's access to it. Returns the problem count."""
    problems = 0
    for m in mirrors:
        access = github_push_access(token, m["slug"])
        state = m["status"] or "?"
        if m["error"]:
            state += " (" + (redact(m["error"]).strip().splitlines() or [""])[0][:60] + ")"
        text = {True: "push ok", False: "NO PUSH ACCESS", None: "github unreadable"}[access]
        problems += access is not True
        print(f"  {'ok  ' if access else 'FAIL'} {m['project'].split('/')[-1]:<16} {m['slug']:<34} "
              f"now: {state:<60.60} token: {text}")
    return problems


def wait_for_sync(enc, mid, seconds=300):
    """Poll until the mirror leaves the queue. Returns (status, error)."""
    deadline = time.time() + seconds
    status, error = None, None
    while time.time() < deadline:
        time.sleep(5)
        mirrors, err = list_mirrors(enc)
        if err:
            error = f"could not read the mirror: {err}"
            continue
        cur = next((m for m in mirrors if m["id"] == mid), None)
        if not cur:
            return "gone", None
        status, error = cur.get("update_status"), cur.get("last_error")
        if status in ("finished", "failed"):
            return status, error
    return status, error or f"not finished after {seconds} s; it may still finish, check it"


def create_mirror(m, url, settings, known):
    """POST the new mirror, retrying. Returns (mirror or None, what went wrong or None).

    A POST that timed out may have landed, so after each failure the list decides: a
    mirror for this repo whose id is not in `known` (the ids before the delete) is ours.
    """
    for attempt in range(CREATE_ATTEMPTS):
        created, err = glab(f"projects/{m['enc']}/remote_mirrors", "POST", {"url": url, **settings})
        if created and "id" in created:
            return created, None
        time.sleep(5)
        mirrors, read_err = list_mirrors(m["enc"])
        for cur in mirrors or []:
            if cur["id"] not in known and slug_of(cur.get("url", "")) == m["slug"]:
                return cur, None
    outcome = f"a new one MAY EXIST (could not check: {read_err})" if read_err else "no new one was created"
    return None, f"{outcome}: {err or 'no id returned'}"


def replace(m, token):
    """Delete, recreate and sync one mirror. Returns True when the new one synced."""
    name = m["project"].split("/")[-1]
    settings = {"enabled": True, "auth_method": "password",
                "only_protected_branches": m["only_protected"],
                "keep_divergent_refs": m["keep_divergent"]}
    before, err = list_mirrors(m["enc"])
    if err:
        print(f"  FAIL read    {name}: {err}; mirror {m['id']} was not touched")
        return False
    known = {cur["id"] for cur in before}
    # Printed first, so an interrupted run still says what to recreate.
    print(f"  replacing    {name}: mirror {m['id']} to {m['slug']}, settings {json.dumps(settings)}")

    _, err = glab(f"projects/{m['enc']}/remote_mirrors/{m['id']}", "DELETE")
    if err:
        # A DELETE that timed out may have landed: believe the list, not the error.
        mirrors, read_err = list_mirrors(m["enc"])
        if read_err:
            print(f"  FAIL delete  {name}: {err}; mirror {m['id']} MAY BE DELETED (could not check: {read_err})")
            return False
        if any(cur["id"] == m["id"] for cur in mirrors):
            print(f"  FAIL delete  {name}: {err}; mirror {m['id']} is still there")
            return False

    created, err = create_mirror(m, f"https://{USER}:{token}@github.com/{m['slug']}.git", settings, known)
    if not created:
        print(f"  FAIL CREATE  {name}: mirror {m['id']} is DELETED and {redact(err)}\n"
              f"       check the project's mirrors, and if it is missing recreate it by hand with the settings above; a full rerun will not see it")
        return False
    new_id, url = created["id"], created.get("url", "")
    if not url.startswith("https://*****:*****@") or slug_of(url) != m["slug"]:
        print(f"  FAIL readback {name}: new mirror {new_id} stored URL is {redact(url) or 'missing'}")
        return False

    _, sync_err = glab(f"projects/{m['enc']}/remote_mirrors/{new_id}/sync", "POST")
    if sync_err:
        print(f"  FAIL sync    {name}: new mirror {new_id}, sync request refused: {sync_err}")
        return False
    status, error = wait_for_sync(m["enc"], new_id)
    if status != "finished":
        detail = redact(error).strip()[:160]
        print(f"  FAIL sync    {name}: new mirror {new_id} status={status} {detail}")
        return False
    print(f"  replaced     {name}: mirror {m['id']} -> {new_id}, synced")
    return True


def run(args, token):
    print(f"refresh-mirror-token - {'APPLY' if args.apply else 'DRY RUN (no changes)'}\n")
    mirrors, problems = collect(args.projects, args.only_failing)
    if not mirrors and not problems:
        if args.only_failing:
            print("no failing github.com push mirrors")
            return 0
        die("no github.com push mirrors found")
    problems += check_access(token, mirrors)

    if not args.apply:
        print(f"\n{len(mirrors)} mirror(s), {problems} problem(s) - dry run, nothing changed")
        return 1 if problems else 0
    if problems:
        print(f"\n{len(mirrors)} mirror(s), {problems} problem(s) - nothing changed; "
              "fix them, or name only the projects to replace")
        return 1

    print()
    for done, m in enumerate(mirrors):
        if not replace(m, token):
            rest = [x["project"].split("/")[-1] for x in mirrors[done + 1:]]
            print(f"\nstopped: {done} of {len(mirrors)} replaced; not touched: {' '.join(rest) or 'none'}")
            return 1
    print(f"\n{len(mirrors)} mirror(s) replaced, 0 problems")
    print("Next: check-mirrors.py --deep (the fleet tripwire, ~/Projects/check-mirrors.py)")
    return 0


def self_test():
    """Offline: a fake GitLab, a fake GitHub check and no sleeping."""
    g = globals()
    saved = {k: g[k] for k in ("glab", "github_push_access")}
    real_sleep, real_run = time.sleep, subprocess.run
    token = "github_pat_" + "S3cret" * 12
    failures = []

    class Fake:
        def __init__(self, names=("a", "b"), **faults):
            self.faults, self.next_id, self.writes = faults, 100, []
            self.mirrors = {n: [self.mirror(i + 1, n)] for i, n in enumerate(names)}

        @staticmethod
        def mirror(mid, name):
            return {"id": mid, "url": f"https://*****:*****@github.com/{USER}/{name}.git", "enabled": True,
                    "auth_method": "password", "update_status": "finished", "last_error": None,
                    "only_protected_branches": True, "keep_divergent_refs": False}

        def fault(self, key):
            """A fault is a list of outcomes, one per call: None, 'lost' or 'landed'."""
            queue = self.faults.get(key) or [None]
            return queue.pop(0)

        def __call__(self, path, method="GET", body=None):
            if path.startswith("users/"):
                if self.fault("projects"):
                    return None, "502"
                return [{"path_with_namespace": f"{USER}/{n}"} for n in self.mirrors], None
            name = re.match(r"projects/[^/]*%2F([^/]+)/", path).group(1)
            if method == "GET":
                return (None, "502") if self.fault(f"read {name}") else (list(self.mirrors.get(name, [])), None)
            kind = "sync" if path.endswith("/sync") else method
            self.writes.append(f"{kind} {name}")
            fault = self.fault(f"{kind} {name}")
            if fault == "lost":
                return None, "TimeoutExpired"
            if kind == "DELETE":
                mid = int(path.rsplit("/", 1)[1])
                self.mirrors[name] = [m for m in self.mirrors[name] if m["id"] != mid]
            elif kind == "POST":
                self.next_id += 1
                self.mirrors[name].append(self.mirror(self.next_id, name))
                if self.faults.get("sync fails"):
                    self.mirrors[name][-1].update(update_status="failed", last_error="403")
            if fault == "landed":
                return None, "TimeoutExpired"
            return (dict(self.mirrors[name][-1]) if kind == "POST" else {}), None

    def check(label, fake, argv, want_rc, want_text="", want_writes=None, access=lambda t, s: True):
        g["glab"], g["github_push_access"] = fake, access
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                rc = run(parse_args(argv), token)
            except SystemExit as e:
                rc = e.code
        text = out.getvalue()
        if (rc != want_rc or want_text not in text or "S3cret" in text
                or (want_writes is not None and fake.writes != want_writes)):
            failures.append(label)
            print(f"FAIL {label}: rc={rc} writes={fake.writes}\n{text}")

    every = ["DELETE a", "POST a", "sync a", "DELETE b", "POST b", "sync b"]
    try:
        time.sleep = lambda s: None
        check("dry run writes nothing", Fake(), [], 0, "nothing changed", [])
        check("apply replaces all", Fake(), ["--apply"], 0, "2 mirror(s) replaced", every)
        check("no access stops before any change", Fake(), ["--apply"], 1, "NO PUSH ACCESS", [],
              lambda t, s: not s.endswith("/b"))
        check("unreadable project is a problem", Fake(**{"read b": ["lost"]}), ["--apply"], 1, "FAIL read", [])
        check("unreadable project list", Fake(projects=["lost"]), ["--apply"], 2, "could not list", [])
        check("named project without a mirror", Fake(), ["--apply", "a", "typo"], 1, "FAIL missing", [])
        check("nothing failing", Fake(), ["--only-failing"], 0, "no failing", [])
        check("first failed sync stops the run", Fake(**{"sync fails": True}), ["--apply"], 1,
              "not touched: b", every[:3])
        check("delete that did not land", Fake(**{"DELETE a": ["lost"]}), ["--apply"], 1, "still there", every[:1])
        check("delete that landed", Fake(**{"DELETE a": ["landed"]}), ["--apply"], 0, "2 mirror(s) replaced", every)
        check("create retried", Fake(**{"POST a": ["lost"]}), ["--apply"], 0, "2 mirror(s) replaced",
              ["DELETE a", "POST a"] + every[1:])
        check("create that landed is not repeated", Fake(**{"POST a": ["landed"]}), ["--apply"], 0,
              "2 mirror(s) replaced", every)
        check("create never lands", Fake(**{"POST a": ["lost"] * 3}), ["--apply"], 1, "is DELETED",
              ["DELETE a"] + ["POST a"] * 3)
        check("last create landed", Fake(**{"POST a": ["lost", "lost", "landed"]}), ["--apply"], 0,
              "2 mirror(s) replaced", ["DELETE a", "POST a", "POST a"] + every[1:])
        check("last create unknown", Fake(**{"POST a": ["lost"] * 3, "read a": [None, None] + ["lost"] * 3}),
              ["--apply"], 1, "MAY EXIST", ["DELETE a"] + ["POST a"] * 3)
        fake = Fake(**{"POST a": ["lost"] * 3})
        fake.mirrors["a"].append({**Fake.mirror(50, "a"), "enabled": False})
        check("older mirror is not adopted", fake, ["--apply"], 1, "is DELETED", ["DELETE a"] + ["POST a"] * 3)
        check("refused sync", Fake(**{"sync a": ["lost"]}), ["--apply"], 1, "sync request refused", every[:3])
        check("unread before delete", Fake(**{"read a": [None, "lost"]}), ["--apply"], 1, "was not touched", [])
        check("one failed poll", Fake(**{"read a": [None, None, "lost"]}), ["--apply"], 0, "2 mirror(s) replaced", every)
        for key, value in (("auth_method", "ssh_public_key"), ("mirror_branch_regex", "^v")):
            fake = Fake()
            fake.mirrors["b"][0][key] = value
            check(f"{key} is left alone", fake, ["--apply"], 1, "FAIL kind", [])
        fake = Fake()
        fake.mirrors["b"][0]["enabled"] = False
        check("disabled mirror is named", fake, ["--apply"], 0, "is disabled", every[:3])

        out = io.StringIO()
        with contextlib.redirect_stderr(out), contextlib.suppress(SystemExit):
            os.environ.pop("MIRROR_GITHUB_TOKEN", None)
            read_token(token)
        if "S3cret" in out.getvalue() or "not an op://" not in out.getvalue():
            failures.append("token given as --ref")
            print("FAIL token given as --ref")

        g["glab"] = saved["glab"]
        subprocess.run = lambda cmd, **k: subprocess.CompletedProcess(
            cmd, 1, "", "x" * 130 + f" https://{USER}:{token}@github.com/a/b.git")
        if "S3cret" in glab("x")[1] or "github_pat_" in glab("x")[1]:
            failures.append("token cut in an error")
            print("FAIL token cut in an error")
    finally:
        g.update(saved)
        time.sleep, subprocess.run = real_sleep, real_run
    print(f"refresh-mirror-token self-test: {'FAILED' if failures else 'ok'}")
    return 1 if failures else 0


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Give GitLab push mirrors the current GitHub token.")
    ap.add_argument("projects", nargs="*", help="project names (default: every project in the user's namespace)")
    ap.add_argument("--apply", action="store_true", help="really replace the mirrors (default is a dry run)")
    ap.add_argument("--only-failing", action="store_true",
                    help="only mirrors whose last sync failed; not for a rotation, it misses quiet repos")
    ap.add_argument("--ref", default=None, help="1Password reference to read instead of $MIRROR_GITHUB_TOKEN")
    ap.add_argument("--self-test", action="store_true", help="run the offline self-test")
    return ap.parse_args(argv)


def main():
    sys.stdout.reconfigure(line_buffering=True)  # an interrupted run keeps its output
    args = parse_args()
    if args.self_test:
        return self_test()
    if not shutil.which("glab"):
        die("glab not found on PATH")
    return run(args, read_token(args.ref))


if __name__ == "__main__":
    sys.exit(main())
