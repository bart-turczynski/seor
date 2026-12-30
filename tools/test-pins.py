#!/usr/bin/env python3
"""Tests of tools/pins.py on made-up repositories. No network.

Four packages stand for the fleet: ssrfr, robotstxtr (pins ssrfr), sitemapr
(pins both) and rseo (pins all three).
"""

import contextlib
import importlib.util
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("pins", HERE / "pins.py")
pins = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pins)

NOWHERE = "0123456789" * 4


class PinsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name).resolve()
        self.addCleanup(os.environ.update, {"PINS_BASE": os.environ.get("PINS_BASE", "")})
        os.environ["PINS_BASE"] = f"file://{self.dir}/server/"
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX"):
            os.environ.pop(name, None)
        self.pinned = {}
        self.ssrfr = self.commit("ssrfr", "1.1.0")
        self.commit("robotstxtr", "0.3.1.9000")
        self.robotstxtr = self.commit(
            "robotstxtr", "0.4.0", {"ssrfr": self.ssrfr}, "release/0.4.0"
        )
        self.commit("sitemapr", "0.0.0.9000")
        self.sitemapr = self.commit(
            "sitemapr", "0.1.0",
            {"robotstxtr": self.robotstxtr, "ssrfr": self.ssrfr}, "release/0.1.0",
        )  # fmt: skip
        self.all = {
            "robotstxtr": self.robotstxtr,
            "sitemapr": self.sitemapr,
            "ssrfr": self.ssrfr,
        }
        self.commit("rseo", "0.1.0.9000", self.all)
        self.root = self.clone("rseo")

    def git(self, where, *args):
        return subprocess.run(
            ["git", "-C", str(where), "-c", "user.name=T", "-c", "user.email=t@example.test",
             "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
            check=True, capture_output=True, text=True,
        ).stdout.strip()  # fmt: skip

    def clone(self, package):
        return self.dir / "clones" / package

    def commit(self, package, version, remotes=None, branch="main", push=True):
        """Commits a DESCRIPTION, and pushes it to the package's server."""
        clone = self.clone(package)
        if not clone.exists():
            name = "seor" if package == "rseo" else package
            server = self.dir / "server" / pins.OWNER / f"{name}.git"
            for path in (clone, server):
                path.mkdir(parents=True)
            self.git(server, "init", "-q", "--bare", "-b", "main")
            self.git(clone, "init", "-q", "-b", "main")
            self.git(clone, "remote", "add", "origin", str(server))
        elif self.git(clone, "branch", "--show-current") != branch:
            known = self.git(clone, "branch", "--list", branch)
            self.git(clone, "checkout", "-q", *([] if known else ["-b"]), branch)
        self.describe(clone, package, version, remotes or {})
        self.git(clone, "add", "-A")
        self.git(clone, "commit", "-q", "--allow-empty", "-m", "x")
        if push:
            self.git(clone, "push", "-q", "origin", branch)
        return self.git(clone, "rev-parse", "HEAD")

    def describe(self, folder, package, version, remotes):
        lines = [f"Package: {package}", f"Version: {version}"]
        if package == "rseo":
            lines += ["Imports:", "    robotstxtr (>= 0.3.1),", "    sitemapr,",
                      "    ssrfr (>= 1.0.0),", "    utils"]  # fmt: skip
            rows = [f"| {f'`{p}`':<12} | 0.0.1   | `{c[:8]}` |" for p, c in remotes.items()]
            (folder / "ARCHITECTURE.md").write_text("\n".join(["# Map", "", *rows, ""]))
            (folder / "tools").mkdir(exist_ok=True)
            (folder / "tools/pins.txt").write_text("# rows\n")
            (folder / "tools/release-replay-steps.txt").write_text(
                "# id\n1a|pass|ssrfr_M|rurl_C\n2a|pass|rurl_M|pslr_C\n3a|pass|rurl_M|sitemapr_M\n"
            )
        if remotes:
            entries = [f"    gitlab::{pins.OWNER}/{p}@{c}" for p, c in remotes.items()]
            lines += ["Remotes:", ",\n".join(entries)]
        (folder / "DESCRIPTION").write_text("\n".join([*lines, "Encoding: UTF-8", ""]))

    def run_pins(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                code = pins.main(["--root", str(self.root), *args])
            except pins.Stop as stop:
                code = 2
                print(stop)
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue()

    def expect(self, args, code, *texts):
        got, out = self.run_pins(*args)
        self.assertEqual(got, code, out)
        for text in texts:
            self.assertIn(text, out)
        return out

    def worktree(self, package, branch):
        path = self.dir / "worktrees" / f"{package}-{len(list(self.dir.glob('worktrees/*')))}"
        self.git(self.clone(package), "worktree", "add", "-q", "--detach", str(path), branch)
        return path

    def land(self, path, branch):
        self.git(path, "commit", "-qam", "Move the pins")
        self.git(path, "push", "-q", "origin", f"HEAD:{branch}")
        return self.git(path, "rev-parse", "HEAD")

    def rows(self, *rows):
        (self.root / "tools/pins.txt").write_text("\n".join([*rows, ""]))

    # check

    def test_pins_that_fit(self):
        self.expect(["check"], 0, "All pins on GitLab fit together.")
        self.expect(["move"], 0, "Every pin is where it should be.")

    def test_two_commits_at_depth_two(self):
        old = self.ssrfr
        new = self.commit("ssrfr", "1.1.0")
        # rseo pins the new ssrfr itself; the old one comes in through robotstxtr.
        self.commit("rseo", "0.1.0.9000", self.all | {"ssrfr": new})
        out = self.expect(["check"], 1, "ssrfr is pinned at 2 commits")
        self.assertRegex(out, rf"{new[:8]} by rseo main")
        self.assertRegex(out, rf"{old[:8]} by robotstxtr release/0.4.0")

    def test_two_commits_only_below_a_pin(self):
        # robotstxtr's branch is right again, but the commit sitemapr pins isn't.
        stray = self.commit("ssrfr", "1.1.0", branch="stray")
        bad = self.commit("robotstxtr", "0.4.0", {"ssrfr": stray}, "release/0.4.0")
        good = self.commit("robotstxtr", "0.4.0", {"ssrfr": self.ssrfr}, "release/0.4.0")
        site = self.commit(
            "sitemapr", "0.1.0", {"robotstxtr": bad, "ssrfr": self.ssrfr}, "release/0.1.0"
        )
        self.commit(
            "rseo", "0.1.0.9000",
            {"robotstxtr": good, "sitemapr": site, "ssrfr": self.ssrfr},
        )  # fmt: skip
        self.expect(
            ["check"], 1, "ssrfr is pinned at 2 commits",
            f"{stray[:8]} by robotstxtr {bad[:8]}, pinned by sitemapr release/0.1.0",
        )  # fmt: skip

    def test_pin_that_is_not_on_its_repository(self):
        self.commit("rseo", "0.1.0.9000", self.all | {"ssrfr": NOWHERE})
        self.expect(["check"], 1, f"ssrfr {NOWHERE} is on no branch or tag")
        # The same for a commit that somebody has, but never pushed.
        local = self.commit("ssrfr", "1.1.0", push=False)
        self.commit("rseo", "0.1.0.9000", self.all | {"ssrfr": local})
        self.expect(["check"], 1, f"ssrfr {local} is on no branch or tag")

    def test_pin_to_a_branch_name(self):
        self.commit("rseo", "0.1.0.9000", self.all | {"ssrfr": "main"})
        self.expect(["check"], 1, "ssrfr@main` is not gitlab::")
        self.expect(["move"], 1, "ssrfr@main` is not gitlab::")

    def test_no_network(self):
        os.environ["PINS_BASE"] = f"file://{self.dir}/nothing/"
        out = self.expect(["check"], 2, "git fetch failed")
        self.assertNotIn("fit together", out)
        self.expect(["move"], 2, "git fetch failed")
        self.expect(["check", "--offline"], 0)

    # The tip

    def test_the_release_branch_counts_while_its_version_is_not_out(self):
        clone = self.clone("ssrfr")
        self.commit("ssrfr", "1.0.0", branch="release/1.0.x")
        self.git(clone, "tag", "v1.0.0")
        self.git(clone, "push", "-q", "origin", "v1.0.0")
        self.git(clone, "checkout", "-q", "main")
        self.expect(["check"], 0, f"ssrfr: {self.ssrfr}, main")
        # main can go on with a higher number while 1.1.0 waits on its branch.
        branch = self.commit("ssrfr", "1.1.0", branch="release/1.1.0")
        self.commit("ssrfr", "1.1.0.9000")
        self.expect(["check"], 1, f"ssrfr: {branch}, release/1.1.0")

    def test_released_pin_goes(self):
        self.git(self.clone("ssrfr"), "tag", "v1.1.0")
        self.git(self.clone("ssrfr"), "push", "-q", "origin", "v1.1.0")
        self.commit("ssrfr", "1.1.0.9000")
        self.expect(["check"], 1, "pins ssrfr 1.1.0, which is released")
        out = self.expect(["move"], 1, "take the pin out first")
        self.assertNotIn("Every pin is where", out)

    def test_two_branches_with_one_version(self):
        self.commit("ssrfr", "1.1.0", branch="release/1.1.0")
        final = self.commit("ssrfr", "1.1.0", branch="release/1.1.0-final")
        for command in ("check", "move"):
            self.expect([command], 1, "release/1.1.0 and release/1.1.0-final have the same")
        self.rows("branch|ssrfr|release/1.1.0-final|the second try")
        self.expect(["move"], 0, f"ssrfr: {final}, release/1.1.0-final")

    def test_named_branch_that_does_not_exist(self):
        self.rows("branch|ssrfr|release/9.9.9|a typo")
        for command in ("check", "move"):
            self.expect([command], 1, "names release/9.9.9, which doesn't exist")

    # Behind on purpose

    def test_reason_for_a_pin_that_is_behind(self):
        tip = self.commit("ssrfr", "1.1.0")
        self.expect(["check"], 1, ": behind by 1")
        self.rows(f"behind|ssrfr|{self.ssrfr}|{tip}|same installed code")
        self.expect(["check"], 0, f"kept at {self.ssrfr}: same installed code")
        self.expect(["move"], 0, "Every pin is where it should be.")
        # The reason was for that tip. It says nothing about the next one.
        self.commit("ssrfr", "1.1.0")
        self.expect(["check"], 1, "the `behind` row in tools/pins.txt is for")

    def test_kept_commit_whose_own_pins_do_not_fit(self):
        self.commit("ssrfr", "1.1.0")
        tip = self.commit("robotstxtr", "0.4.0", {"ssrfr": self.ssrfr}, "release/0.4.0")
        self.rows(f"behind|robotstxtr|{self.robotstxtr}|{tip}|no time")
        self.expect(["move"], 1, "robotstxtr is kept by", "don't fit: ssrfr")

    def test_reason_that_keeps_a_released_commit(self):
        out = self.commit("ssrfr", "1.0.0", branch="release/1.0.x")
        self.git(self.clone("ssrfr"), "tag", "v1.0.0")
        self.git(self.clone("ssrfr"), "push", "-q", "origin", "v1.0.0")
        self.rows(f"behind|ssrfr|{out}|{self.ssrfr}|a slip")
        for command in ("check", "move"):
            self.expect([command], 1, f"{out[:8]} in tools/pins.txt is released")

    def test_kept_package_whose_branch_has_a_bad_pin(self):
        tip = self.commit("robotstxtr", "0.4.0", {"ssrfr": NOWHERE}, "release/0.4.0")
        self.rows(f"behind|robotstxtr|{self.robotstxtr}|{tip}|no time")
        self.expect(["check"], 1, f"ssrfr {NOWHERE} is on no branch or tag")
        self.expect(["move"], 1, "robotstxtr is kept by", "don't fit: ssrfr")

    def test_two_remotes_fields(self):
        path = self.root / "DESCRIPTION"
        path.write_text(
            path.read_text() + f"Remotes: gitlab::{pins.OWNER}/ssrfr@{NOWHERE}\n"
        )
        self.expect(["check", "--offline"], 1, "more than one Remotes field")
        self.git(self.root, "commit", "-qam", "x")
        self.git(self.root, "push", "-q", "origin", "main")
        for command in ("check", "move"):
            self.expect([command], 1, "rseo main: DESCRIPTION has more than one Remotes")

    def test_package_that_only_the_pins_name(self):
        extra = self.commit("raddr", "0.2.0", {"ssrfr": self.ssrfr})
        self.commit("rseo", "0.1.0.9000", self.all | {"raddr": extra})
        self.commit("ssrfr", "1.1.0")
        self.expect(["move"], 0, "  raddr, branch main\n    ssrfr:",
                    f"    raddr: {extra[:8]} -> the new commit of main")  # fmt: skip

    def test_pins_in_this_folder_that_no_branch_has(self):
        for name in ("DESCRIPTION", "ARCHITECTURE.md"):
            path = self.root / name
            text = path.read_text().replace(self.ssrfr, NOWHERE)
            path.write_text(text.replace(self.ssrfr[:8], NOWHERE[:8]))
        self.expect(["check"], 0, "NOT CHECKED: the pins in")

    # The gate's part

    def test_offline(self):
        self.expect(["check", "--offline"], 0)
        page = self.root / "ARCHITECTURE.md"
        page.write_text(page.read_text().replace(self.ssrfr[:8], NOWHERE[:8]))
        self.expect(["check", "--offline"], 1, "ssrfr: Remotes has")
        self.rows("behind|ssrfr|abc|def|short commits")
        self.expect(["check", "--offline"], 1, "tools/pins.txt:1 is not a row")

    # move

    def test_the_fourth_of_january(self):
        """ssrfr gets a release branch; the pins follow in three rounds."""
        self.commit("rseo", "0.2.0", self.all, "release/0.2.0")
        new = self.commit("ssrfr", "1.1.0", branch="release/1.1.0")
        self.commit("ssrfr", "1.1.0.9000")
        out = self.expect(["move"], 0, "Dry run", "the release replay: 1a 3a")
        order = [out.index(x) for x in (
            "Round 1\n  robotstxtr, branch release/0.4.0\n    ssrfr",
            "Round 2, once round 1 is on its branches\n  sitemapr, branch release/0.1.0",
            "Round 3, once round 2 is on its branches\n  rseo, branch main",
            "  rseo, branch release/0.2.0")]  # fmt: skip
        self.assertEqual(order, sorted(order))
        self.assertIn("robotstxtr: " + self.robotstxtr[:8] + " -> the new commit of", out)

        robots = self.worktree("robotstxtr", "release/0.4.0")
        site = self.worktree("sitemapr", "release/0.1.0")
        before = (robots / "DESCRIPTION").read_text()
        # Without --write nothing changes, and one refusal stops every write.
        self.expect(["move", f"robotstxtr={robots}"], 0, "Dry run")
        self.expect(
            ["move", "--write", f"robotstxtr={robots}", f"sitemapr={site}"],
            1, "sitemapr has to wait for robotstxtr",
        )  # fmt: skip
        self.assertEqual((robots / "DESCRIPTION").read_text(), before)

        self.expect(["move", "--write", f"robotstxtr={robots}"], 0, "Nothing was committed")
        after = (robots / "DESCRIPTION").read_text()
        self.assertEqual(after, before.replace(self.ssrfr, new))
        self.assertEqual(self.git(robots, "status", "--porcelain"), "M DESCRIPTION")
        robots_new = self.land(robots, "release/0.4.0")

        self.expect(["move", "--write", f"sitemapr={site}"], 0)
        self.assertEqual(
            pins.read_pins((site / "DESCRIPTION").read_text())[0],
            {"robotstxtr": robots_new, "ssrfr": new},
        )
        site_new = self.land(site, "release/0.1.0")

        for branch in ("main", "release/0.2.0"):
            here = self.worktree("rseo", branch)
            self.expect(["move", "--write", f"rseo={here}"], 0)
            page = (here / "ARCHITECTURE.md").read_text()
            self.assertIn(f"| `sitemapr`   | 0.1.0   | `{site_new[:8]}` |", page)
            self.assertEqual(pins.offline(here), [])
            self.land(here, branch)
        self.expect(["check"], 0, "All pins on GitLab fit together.")

    def test_where_move_refuses_to_write(self):
        self.commit("ssrfr", "1.1.0")
        clone = self.clone("robotstxtr")
        self.git(clone, "checkout", "-q", "release/0.4.0")
        self.expect(
            ["move", "--write", f"robotstxtr={clone}"], 1, "is not a linked worktree"
        )
        old = self.worktree("robotstxtr", "main")
        self.expect(["move", "--write", f"robotstxtr={old}"], 1, "doesn't contain the tip")
        other = self.worktree("sitemapr", "release/0.1.0")
        self.expect(["move", "--write", f"robotstxtr={other}"], 1, "holds sitemapr")
        self.expect(["move", "--write"], 2, "--write needs")
        # A link out of the worktree must not carry the write into a clone.
        linked = self.worktree("robotstxtr", "release/0.4.0")
        (linked / "DESCRIPTION").unlink()
        (linked / "DESCRIPTION").symlink_to(clone / "DESCRIPTION")
        self.expect(["move", "--write", f"robotstxtr={linked}"], 1, "is a symbolic link")
        self.assertEqual(self.git(clone, "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
