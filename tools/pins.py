#!/usr/bin/env python3
"""Checks and moves the commits at which the packages pin each other.

  tools/pins.py check             do all pins fit together? (reads GitLab)
  tools/pins.py check --offline   only this commit's own files; the gate runs it
  tools/pins.py move [PACKAGE=WORKTREE ...] [--write]
                                  the plan; with --write, also into the worktrees

A pin is a line `gitlab::owner/repository@commit` in a `Remotes:` field.

THE TIP is where a pin should be: the newest commit of the package's release
branch while there is one, otherwise of main. "While there is one" means a branch
`release/...` whose DESCRIPTION has a version above the repository's highest v*
tag. The highest such version counts. If two branches have it, or another one is
meant, tools/pins.txt names the branch. This package's pins are on two branches,
main and its release branch, and both are checked.

A pin that is behind the tip on purpose needs a row with the reason in
tools/pins.txt. The row names the tip it was written for, so it ends when that
branch moves on.

`check` reports: a pin that is no full commit, or is on no branch or tag of its
repository; a pin that is not at the tip and has no reason; a package pinned at
two commits, at any depth; and a pin to a version that is already released (it
has a v* tag), which should go (design/release-checklist.md, step 13).

`move` works in rounds, because a package that gets a new pin gets a new commit,
which the packages that pin it can only name once it is on the branch. It writes
DESCRIPTION, and here also the table in ARCHITECTURE.md. It writes only in a
linked worktree that contains the tip, and commits nothing. Run it again after
each round. It plans nothing while there is a pin to a released version.

Both judge the branches on GitLab, not the files in this folder, except
tools/pins.txt and the names in Imports.

It uses copies of the repositories in a temporary folder and never touches the
clones in ~/Projects. PINS_BASE replaces `git@gitlab.com:` (the tests use it).

Exit 0: everything fits, or the plan can be carried out. Exit 1: something was
found. Exit 2: wrong usage, or a repository couldn't be read: no result.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

OWNER = "bart-turczynski"
SELF, SELF_REPO = "rseo", "seor"
BASE_R = {"utils", "tools", "stats", "methods", "parallel"}
SHA = re.compile(r"[0-9a-f]{40}")
PIN = re.compile(rf"gitlab::{OWNER}/([A-Za-z][A-Za-z0-9.]*)@([0-9a-f]{{40}})")
TABLE = re.compile(r"^\| `([^`]+)` *\| *([0-9][0-9.]*) *\| `([0-9a-f]{8})` *\|$", re.M)


class Stop(Exception):
    """No result: exit 2."""


def git(where, *args, ok=(0,)):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes -o ConnectTimeout=20")
    # A hook sets GIT_DIR and the like, which would redirect every call here.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX"):
        env.pop(name, None)
    done = subprocess.run(
        ["git", "-C", str(where), *args], capture_output=True, text=True, env=env
    )
    if done.returncode not in ok:
        raise Stop(f"git {args[0]} failed in {where}: {done.stderr.strip()}")
    return done


def version(text):
    return tuple(int(x) for x in re.findall(r"\d+", text))


def field(description, name):
    found = re.search(rf"^{name}:(.*(?:\n[ \t].*)*)", description, re.M)
    return found.group(1).strip() if found else ""


def entries(description, name):
    return [x.strip() for x in field(description, name).split(",") if x.strip()]


def read_pins(description):
    """The pins as {package: commit}, and what is wrong with the field."""
    pins, wrong = {}, []
    if len(re.findall(r"^Remotes:", description, re.M)) > 1:
        wrong.append("DESCRIPTION has more than one Remotes field")
    for entry in entries(description, "Remotes"):
        found = PIN.fullmatch(entry)
        if not found:
            wrong.append(f"`{entry}` is not gitlab::{OWNER}/<repository>@<full commit>")
        elif found[1] in pins:
            wrong.append(f"{found[1]} is in Remotes twice")
        else:
            pins[found[1]] = found[2]
    return pins, wrong


def read_rows(path):
    """tools/pins.txt as {package: branch}, {package: (commit, tip, why)}, faults."""
    branches, behind, wrong = {}, {}, []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cells = [x.strip() for x in line.split("|")]
        if cells[0] == "branch" and len(cells) == 4 and all(cells):
            rows, value = branches, cells[2]
        elif (
            cells[0] == "behind"
            and len(cells) == 5
            and all(cells)
            and SHA.fullmatch(cells[2])
            and SHA.fullmatch(cells[3])
        ):
            rows, value = behind, tuple(cells[2:])
        else:
            wrong.append(f"tools/pins.txt:{number} is not a row the header describes")
            continue
        if cells[1] in rows:
            wrong.append(f"tools/pins.txt:{number}: second `{cells[0]}` row for {cells[1]}")
        rows[cells[1]] = value
    return branches, behind, wrong


def offline(root):
    """What this commit alone can get wrong. No other package can turn it red."""
    description = (root / "DESCRIPTION").read_text()
    pins, wrong = read_pins(description)
    imports = {re.split(r"[\s(]", x)[0] for x in entries(description, "Imports")}
    wrong += [f"{p} is in Remotes but not in Imports" for p in sorted(set(pins) - imports)]
    table = {p: c for p, _, c in TABLE.findall((root / "ARCHITECTURE.md").read_text())}
    for package in sorted(set(pins) | set(table)):
        ours, theirs = pins.get(package, "")[:8], table.get(package, "")
        if ours != theirs:
            wrong.append(
                f"{package}: Remotes has {ours or 'no pin'}, "
                f"the table in ARCHITECTURE.md {theirs or 'no row'}"
            )
    return wrong + read_rows(root / "tools/pins.txt")[2]


class Repo:
    """A copy of one repository, as its server has it now."""

    def __init__(self, folder, package):
        self.package = package
        self.dir = Path(folder) / package
        name = SELF_REPO if package == SELF else package
        url = f"{os.environ.get('PINS_BASE', 'git@gitlab.com:')}{OWNER}/{name}.git"
        git(folder, "init", "-q", "--bare", str(self.dir))
        git(self.dir, "fetch", "-q", "--no-tags", "--filter=blob:none", url,
            "+refs/heads/*:refs/heads/*", "+refs/tags/*:refs/tags/*")  # fmt: skip
        self.branches, tags, self.known = {}, [], {}
        refs = git(self.dir, "for-each-ref", "--format=%(objectname) %(refname)").stdout
        for line in refs.splitlines():
            commit, ref = line.split(" ", 1)
            if ref.startswith("refs/heads/"):
                self.branches[ref[11:]] = commit
            elif re.fullmatch(r"refs/tags/v\d+(\.\d+)*", ref):
                tags.append(version(ref))
        self.released = max(tags, default=())

    def has(self, commit):
        """Whether a branch or a tag of the repository contains the commit."""
        if git(self.dir, "cat-file", "-e", commit, ok=(0, 1, 128)).returncode:
            return False
        refs = git(self.dir, "for-each-ref", "--contains", commit, ok=(0, 128, 129))
        return bool(refs.stdout.strip())

    def description(self, commit):
        if commit not in self.known:
            if not git(self.dir, "ls-tree", commit, "DESCRIPTION").stdout:
                raise Stop(f"{self.package} {commit[:8]} has no DESCRIPTION")
            self.known[commit] = git(self.dir, "show", f"{commit}:DESCRIPTION").stdout
        return self.known[commit]

    def version(self, commit):
        return field(self.description(commit), "Version")

    def distance(self, commit, tip):
        ahead, behind = git(
            self.dir, "rev-list", "--left-right", "--count", f"{commit}...{tip}"
        ).stdout.split()
        text = f"behind by {behind}"
        return text if ahead == "0" else f"{text}, and has {ahead} that it lacks"


class Fleet:
    """Every package at the commit where it should be pinned."""

    def __init__(self, root, folder):
        self.folder, self.repos = folder, {}
        self.named, self.behind, self.wrong = read_rows(root / "tools/pins.txt")
        imports = entries((root / "DESCRIPTION").read_text(), "Imports")
        todo = sorted({re.split(r"[\s(]", x)[0] for x in imports} - BASE_R)
        self.target, self.branch, self.kept = {}, {}, {}
        # (package, branch, commit) of every branch whose pins have to be right,
        # and the same for the commits that tools/pins.txt keeps.
        self.roots, self.kept_roots = [], []
        repo = self.repo(SELF)
        own = [x for x in dict.fromkeys(["main", self.choose(SELF)]) if x]
        for name in own:
            todo += self.pins(SELF, repo.branches[name])
        while todo:
            package = todo.pop(0)
            if package in self.target:
                continue
            self.settle(package)
            branch, commit = self.branch[package], self.target[package]
            if commit:
                tip = self.repo(package).branches[branch]
                self.roots.append((package, branch, tip))
                todo += self.pins(package, tip)
                if package in self.kept:
                    label = f"at the kept commit {commit[:8]}"
                    self.kept_roots.append((package, label, commit))
                    todo += self.pins(package, commit)
        for package in sorted((set(self.named) | set(self.behind)) - set(self.target)):
            if package != SELF:
                self.wrong.append(f"tools/pins.txt: nothing here is called {package}")
        self.roots += [(SELF, x, repo.branches[x]) for x in own]

    def repo(self, package):
        if package not in self.repos:
            self.repos[package] = Repo(self.folder, package)
        return self.repos[package]

    def pins(self, package, commit):
        return read_pins(self.repo(package).description(commit))[0]

    def choose(self, package):
        """The name of the branch whose newest commit is the tip."""
        repo = self.repo(package)
        if "main" not in repo.branches:
            raise Stop(f"{package} has no branch main")
        coming = {}
        for name, commit in repo.branches.items():
            if name.startswith("release/"):
                number = version(repo.version(commit))
                if number > repo.released:
                    coming[name] = number
        named = self.named.get(package)
        if named in coming:
            return named
        if named:
            state = "is released or older" if named in repo.branches else "doesn't exist"
            self.wrong.append(f"{package}: tools/pins.txt names {named}, which {state}")
            if named not in repo.branches:
                return None
        best = [x for x in coming if coming[x] == max(coming.values())]
        if len(best) > 1:
            self.wrong.append(
                f"{package}: {' and '.join(sorted(best))} have the same version; "
                "name one in tools/pins.txt"
            )
            return None
        return best[0] if best else "main"

    def settle(self, package):
        branch = self.branch[package] = self.choose(package)
        tip = self.target[package] = branch and self.repo(package).branches[branch]
        if tip and package in self.behind:
            commit, written_for, why = self.behind[package]
            if written_for != tip:
                self.wrong.append(
                    f"{package}: the `behind` row in tools/pins.txt is for "
                    f"{written_for[:8]}, but {branch} is at {tip[:8]} now"
                )
            elif not self.repo(package).has(commit):
                self.wrong.append(
                    f"{package}: {commit[:8]} in tools/pins.txt is on no branch or tag"
                )
            elif self.is_released(package, commit):
                self.wrong.append(
                    f"{package}: {commit[:8]} in tools/pins.txt is released: its pins go "
                    "(release-checklist.md, step 13)"
                )
            else:
                self.target[package], self.kept[package] = commit, why

    def is_released(self, package, commit):
        repo = self.repo(package)
        return repo.has(commit) and version(repo.version(commit)) <= repo.released

    # check ------------------------------------------------------------------

    def check(self):
        wrong = list(self.wrong)
        for package, branch, commit in self.roots + self.kept_roots:
            for pinned, at in self.pins(package, commit).items():
                goal = self.target[pinned]
                repo = self.repo(pinned)
                if not repo.has(at) or not goal:
                    continue
                if self.is_released(pinned, at):
                    wrong.append(
                        f"{package} {branch} pins {pinned} {repo.version(at)}, which is "
                        "released: the pin goes (release-checklist.md, step 13)"
                    )
                elif at != goal:
                    kept = " (kept by tools/pins.txt)" if pinned in self.kept else ""
                    wrong.append(
                        f"{package} {branch} pins {pinned} at {at[:8]}; it should be at "
                        f"{goal[:8]}, {self.branch[pinned]}{kept}: "
                        f"{repo.distance(at, goal)}"
                    )
        return wrong + self.walk()

    def walk(self):
        """Follows each pin to the commit it names, and that commit's pins."""
        wrong, places, seen = [], {}, set()
        todo = [(p, c, f"{p} {b}") for p, b, c in self.roots + self.kept_roots]
        while todo:
            package, commit, label = todo.pop(0)
            if (package, commit) in seen:
                continue
            seen.add((package, commit))
            pins, faults = read_pins(self.repo(package).description(commit))
            wrong += [f"{label}: {x}" for x in faults]
            for pinned, at in pins.items():
                places.setdefault(pinned, {}).setdefault(at, []).append(label)
                if self.repo(pinned).has(at):
                    todo.append((pinned, at, f"{pinned} {at[:8]}, pinned by {label}"))
        for pinned, commits in sorted(places.items()):
            for at, labels in commits.items():
                if not self.repo(pinned).has(at):
                    wrong.append(
                        f"{pinned} {at} is on no branch or tag of its repository; "
                        f"pinned by {'; '.join(labels)}"
                    )
            if len(commits) > 1:
                lines = [f"\n    {at[:8]} by {'; '.join(x)}" for at, x in commits.items()]
                wrong.append(f"{pinned} is pinned at {len(commits)} commits:{''.join(lines)}")
        return wrong

    # move -------------------------------------------------------------------

    def plan(self):
        """{(package, branch): (round, {pinned: old commit})}, and what stops it."""
        stops = list(self.wrong)
        for package, branch, commit in self.roots + self.kept_roots:
            pins, faults = read_pins(self.repo(package).description(commit))
            stops += [f"{package} {branch}: {x}" for x in faults]
            stops += [
                f"{package} {branch} pins {x}, which is released: take the pin out first "
                "(release-checklist.md, step 13)"
                for x, at in pins.items()
                if self.is_released(x, at)
            ]
        done, active = {}, []

        def changes(package, commit):
            """The round in which the package gets a new commit (0: never)."""
            level, old = 0, {}
            for pinned, at in self.pins(package, commit).items():
                goal = self.target[pinned]
                if not goal:
                    continue
                under = 0 if pinned in self.kept else round_of(pinned)
                if under or at != goal:
                    level, old[pinned] = max(level, under + 1), at
            return level, old

        def round_of(package):
            if package in active:
                raise Stop(f"the pins go in a circle: {' > '.join([*active, package])}")
            if package not in done:
                active.append(package)
                tip = self.repo(package).branches[self.branch[package]]
                done[package] = changes(package, tip)
                active.pop()
            return done[package][0]

        for package, _, _ in self.roots:
            if package != SELF:
                round_of(package)
        # A new commit on its branch would end the row that keeps the package.
        for package, branch, commit in self.roots + self.kept_roots:
            if package in self.kept:
                level, old = changes(package, commit)
                if level:
                    stops.append(
                        f"{package} is kept by tools/pins.txt, but its pins {branch} "
                        f"don't fit: {', '.join(old)}"
                    )
        moves = {(p, self.branch[p]): x for p, x in done.items() if x[0]}
        for package, branch, commit in self.roots:
            if package == SELF:
                result = changes(package, commit)
                if result[0]:
                    moves[package, branch] = result
        return moves, stops


def replay_rows(root, packages):
    rows = []
    for line in (root / "tools/release-replay-steps.txt").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            names = set(re.findall(r"(\w+)_[MP]\b", line.split("|", 2)[2]))
            if names & packages:
                rows.append(line.split("|")[0])
    return rows


def show_plan(root, fleet, moves):
    waits = {p for p, _ in moves}
    for level in sorted({x[0] for x in moves.values()}):
        after = "" if level == 1 else f", once round {level - 1} is on its branches"
        print(f"\nRound {level}{after}")
        for (package, branch), (at_level, old) in moves.items():
            if at_level != level:
                continue
            print(f"  {package}, branch {branch}")
            for pinned, at in old.items():
                goal = fleet.target[pinned]
                if pinned in waits and pinned not in fleet.kept:
                    goal = f"the new commit of {fleet.branch[pinned]}"
                print(f"    {pinned}: {at[:8]} -> {goal}")
    changed = set(waits)
    for _, old in moves.values():
        changed |= set(old)
    print("\nRelease checks to repeat, once the last round is on its branches:")
    print(f"  the gate and the checks on all systems: {', '.join(sorted(changed))}")
    print(f"  the release replay: {' '.join(replay_rows(root, changed)) or 'no step'}")
    print("  It takes main unless told otherwise: design/release-checklist.md, step 2.")


def write(fleet, moves, worktrees):
    """Checks every worktree first, then writes. Returns what it refuses."""
    texts, refused = {}, []
    waits = {p for p, _ in moves} - set(fleet.kept)
    for package, folder in worktrees.items():
        path = Path(folder).resolve()
        if not (path / "DESCRIPTION").is_file():
            refused.append(f"{path} has no DESCRIPTION")
            continue
        top, own, common = (
            Path(path, git(path, "rev-parse", x).stdout.strip()).resolve()
            for x in ("--show-toplevel", "--git-dir", "--git-common-dir")
        )
        text = (path / "DESCRIPTION").read_text()
        names = {SELF, SELF_REPO} if package == SELF else {package}
        tips = {b: fleet.repo(p).branches[b] for p, b, _ in fleet.roots if p == package}
        pins, wrong = read_pins(text)
        waiting = sorted(set(pins) & waits)
        if top != path or own == common:
            refused.append(f"{path} is not a linked worktree")
        elif any((path / x).is_symlink() for x in ("DESCRIPTION", "ARCHITECTURE.md")):
            refused.append(f"{path}: DESCRIPTION or ARCHITECTURE.md is a symbolic link")
        elif field(text, "Package") not in names:
            refused.append(f"{path} holds {field(text, 'Package')}, not {package}")
        elif not any(
            git(path, "merge-base", "--is-ancestor", x, "HEAD", ok=(0, 1, 128)).returncode == 0
            for x in tips.values()
        ):
            refused.append(f"{path} doesn't contain the tip of {' or '.join(tips)}")
        elif wrong:
            refused += [f"{path}: {x}" for x in wrong]
        elif waiting:
            refused.append(f"{package} has to wait for {', '.join(waiting)}")
        else:
            goals = {
                p: fleet.target[p]
                for p, at in pins.items()
                if fleet.target.get(p) and not fleet.is_released(p, at)
            }
            for pinned, goal in goals.items():
                text = text.replace(f"/{pinned}@{pins[pinned]}", f"/{pinned}@{goal}")
            texts[path / "DESCRIPTION"] = text
            if package == SELF:
                page = path / "ARCHITECTURE.md"
                texts[page] = new_table(fleet, page.read_text(), goals)
    if refused:
        return refused
    for path, text in texts.items():
        if path.read_text() != text:
            path.write_text(text)
            print(f"wrote {path}")
        else:
            print(f"nothing to change in {path}")
    return []


def new_table(fleet, text, goals):
    def row(found):
        package = found[1]
        if package not in goals:
            return found[0]
        goal = goals[package]
        start = found[0].split("|")[1]
        number = fleet.repo(package).version(goal)
        return f"|{start}| {number:<7} | `{goal[:8]}` |"

    return TABLE.sub(row, text)


def report(wrong, fine):
    for line in wrong:
        print(f"- {line}")
    print(f"\n{len(wrong)} found." if wrong else fine)
    return 1 if wrong else 0


def main(argv):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1],
                        help="this repository's folder (the tests use it)")  # fmt: skip
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check")
    check.add_argument("--offline", action="store_true")
    move = commands.add_parser("move")
    move.add_argument("worktrees", nargs="*", metavar="PACKAGE=WORKTREE")
    move.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)

    own = offline(args.root)
    if args.command == "check" and args.offline:
        return report(own, "This commit's pins, table and tools/pins.txt agree.")
    worktrees = {}
    if args.command == "move":
        for pair in args.worktrees:
            package, _, folder = pair.partition("=")
            if not folder or package in worktrees:
                parser.error(f"not PACKAGE=WORKTREE, or named twice: {pair}")
            worktrees[package] = folder
        if args.write and not worktrees:
            parser.error("--write needs PACKAGE=WORKTREE")

    with tempfile.TemporaryDirectory(prefix="pins-") as folder:
        fleet = Fleet(args.root, folder)
        unknown = set(worktrees) - {p for p, _, _ in fleet.roots}
        if unknown:
            parser.error(f"no such package: {', '.join(sorted(unknown))}")
        print("Tips:")
        for package, branch, commit in fleet.roots:
            why = ""
            if package in fleet.kept:
                why = f"\n    kept at {fleet.target[package]}: {fleet.kept[package]}"
            print(f"  {package}: {commit}, {branch}{why}")
        here = read_pins((args.root / "DESCRIPTION").read_text())[0]
        if all(here != fleet.pins(p, c) for p, _, c in fleet.roots if p == SELF):
            print(f"\nNOT CHECKED: the pins in {args.root}, which no branch above has.")
        print()
        if args.command == "check":
            # `own` can repeat what the walk finds on main; say each thing once.
            wrong = list(dict.fromkeys(own + fleet.check()))
            return report(wrong, "All pins on GitLab fit together.")
        moves, stops = fleet.plan()
        if stops:
            return report(stops, "")
        if not moves:
            print("Every pin is where it should be.")
        else:
            show_plan(args.root, fleet, moves)
        if not args.write:
            print("\nDry run: nothing was written.")
            return 0
        print()
        return report(write(fleet, moves, worktrees), "Nothing was committed.")


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Stop as stop:
        print(f"pins: no result: {stop}", file=sys.stderr)
        sys.exit(2)
