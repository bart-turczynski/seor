#!/usr/bin/env python3
"""Shows where the packages' pages on bestpractices.dev differ from their files.

  tools/badge-pages.py                       every package that has a page
  tools/badge-pages.py rurl robotstxtr       only these
  tools/badge-pages.py robotstxtr@release/0.4.0
                                             the file on that branch, not on main

It only reads, and needs no login. It compares every answer on a page with
`.bestpractices.json` on the package's main on GitLab (not the file in this
folder), and prints the field, what the page says and what the file says.

An answer is a status or a justification, at every badge level. "No answer" is a
status `?` or an empty text; the site leaves an empty text out of its data. An
answer on one side only is a difference. Not compared: spaces at either end and
the kind of line break, which the edit form changes; the project's name,
description and the like, unless the file has them; and `achieve_passing_status`
and `achieve_silver_status`, which the site works out itself.

It never saves. design/badges.md says how to bring a page in line with its file.

It asks once per page, with a pause between them, and does not try again: the
site limits the number of requests. Nothing in a request says who asks.

Exit 0: every page equals its file. Exit 1: at least one difference. Exit 2: at
least one page or file couldn't be read, or wrong usage: no full result.
"""

import argparse
import http.client
import json
import re
import sys
import time
import urllib.parse
import urllib.request

SITE = "https://www.bestpractices.dev/projects"
FILES = "https://gitlab.com/bart-turczynski"
# The repository and the number of its page, as in its README's badge.
PAGES = {
    "pagerankr": 13553,
    "pslr": 13430,
    "punycoder": 13429,
    "raddr": 15190,
    "robotstxtr": 15192,
    "rurl": 13394,
    "seor": 14932,
    "sitemapr": 13552,
    "ssrfr": 15191,
}
NAMES = {"rseo": "seor"}  # packages whose repository has another name
PAUSE = 2  # seconds
AGENT = "Mozilla/5.0 (compatible)"
ANSWER = re.compile(r".+_(status|justification)")
BY_SITE = {"achieve_passing_status", "achieve_silver_status"}
# The site's data has a retired criterion's status as the number it stores.
NUMBERS = {0: "?", 1: "Unmet", 2: "N/A", 3: "Met"}


class Unreadable(Exception):
    """A page or a file that gives no answers to compare."""


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def once(pairs):
    """A JSON object; json.loads would keep the last of two equal names."""
    found = dict(pairs)
    if len(found) < len(pairs):
        raise ValueError("a field is there twice")
    return found


def read(what, url):
    """The JSON object at `url`."""
    try:
        found = json.loads(fetch(url), object_pairs_hook=once)
    # HTTPException is not an OSError; a page that is no JSON is a ValueError.
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise Unreadable(f"{what}: {error} ({url})") from error
    if not isinstance(found, dict):
        raise Unreadable(f"{what}: not a JSON object ({url})")
    return found


def read_page(repository):
    number = PAGES[repository]
    page = read("the page", f"{SITE}/{number}.json")
    if page.get("id") != number or "description_good_status" not in page:
        raise Unreadable("the page: the site's answer is not a project's data")
    address = str(page.get("repo_url")).rstrip("/").removesuffix(".git")
    if address.rpartition("/")[2] != repository:
        raise Unreadable(f"the page: project {number} is of {page.get('repo_url')!r}")
    return page


def read_file(repository, branch):
    path = f"{repository}/-/raw/{urllib.parse.quote(branch)}/.bestpractices.json"
    file = read("the file", f"{FILES}/{path}")
    wrong = [name for name, value in file.items() if not isinstance(value, str | None)]
    if wrong:
        raise Unreadable(f"the file: not a text: {', '.join(wrong)}")
    return file


def answers(source):
    """{field: value} without the fields that have no answer."""
    found = {}
    for name, value in source.items():
        # The site shows osps_ac_01_01_status as OSPS-AC-01.01_status.
        if name.startswith("OSPS-"):
            name = re.sub(r"[-.]", "_", name.lower())
        if name.endswith("_status") and type(value) is int:
            value = NUMBERS.get(value, value)
        if value is None:
            value = ""
        value = str(value).replace("\r\n", "\n").strip()
        if value == "?" and name.endswith("_status"):
            value = ""
        if found.setdefault(name, value) != value:
            raise Unreadable(f"two different answers for {name}")
    return {name: value for name, value in found.items() if value}


def differences(page, file):
    """(field, page's value, file's value), None for no answer; the file's order."""
    ours, theirs = answers(file), answers(page)
    names = list(ours) + [
        name
        for name in theirs
        if name not in ours and (name in file or ANSWER.fullmatch(name))
    ]
    return [
        (name, theirs.get(name), ours.get(name))
        for name in names
        if name not in BY_SITE and theirs.get(name) != ours.get(name)
    ]


def show(value):
    # repr() also keeps a control character in a page away from the terminal.
    return "(no answer)" if value is None else repr(value)


def wanted(text):
    name, at, branch = text.partition("@")
    name = NAMES.get(name, name)
    if name not in PAGES or (at and not branch):
        raise argparse.ArgumentTypeError(
            f"{text!r} is not PACKAGE or PACKAGE@BRANCH, with one of {', '.join(PAGES)}"
        )
    return name, branch or "main"


def compare(packages):
    different, unread, pages = 0, 0, {}
    for repository, branch in packages:
        if repository not in pages:
            if pages:
                time.sleep(PAUSE)
            try:
                pages[repository] = read_page(repository)
            except Unreadable as error:
                pages[repository] = error
        page = pages[repository]
        title = f"{repository} (project {PAGES[repository]}, file on {branch})"
        try:
            if isinstance(page, Unreadable):
                raise page
            found = differences(page, read_file(repository, branch))
        except Unreadable as error:
            unread += 1
            print(f"{title}: COULDN'T READ {error}", flush=True)
            continue
        different += bool(found)
        print(f"{title}: {f'{len(found)} different' if found else 'equal'}", flush=True)
        for name, theirs, ours in found:
            print(f"  {name}\n    page: {show(theirs)}\n    file: {show(ours)}")
    equal = len(packages) - different - unread
    print(f"{equal} equal, {different} different, {unread} couldn't be read")
    return 2 if unread else 1 if different else 0


def main(argv):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("package", nargs="*", type=wanted, metavar="PACKAGE[@BRANCH]")
    chosen = parser.parse_args(argv).package
    return compare(list(dict.fromkeys(chosen)) or [(name, "main") for name in PAGES])


if __name__ == "__main__":
    try:
        code = main(sys.argv[1:])
    except Exception as error:  # Python's own code for a crash is 1: "different"
        print(f"no result: {type(error).__name__}: {error}", file=sys.stderr)
        code = 2
    sys.exit(code)
