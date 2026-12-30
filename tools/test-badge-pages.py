#!/usr/bin/env python3
"""Tests of tools/badge-pages.py with a made-up page and file. No network."""

import contextlib
import importlib.util
import io
import json
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("badge_pages", HERE / "badge-pages.py")
badge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(badge)

FILE = {
    "description_good_status": "Met",
    "description_good_justification": "The README says it.",
    "hardening_status": "N/A",
    "hardening_justification": "A library.",
    "osps_ac_01_01_status": "Met",
}
PAGE = {
    "id": 13394,
    "name": "rurl",
    "repo_url": "https://gitlab.com/bart-turczynski/rurl",
    "badge_level": "passing",
    "description_good_status": "Met",
    "description_good_justification": "The README says it.",
    "hardening_status": "N/A",
    "hardening_justification": "A library.",
    "OSPS-AC-01.01_status": "Met",
    # What the site adds without anyone having answered.
    "achieve_passing_status": "Met",
    "governance_status": "?",
    "homepage_url_justification": None,
    "OSPS-BR-01.02_status": 0,
}
PAGE_URL = "https://www.bestpractices.dev/projects/13394.json"
FILE_URL = "https://gitlab.com/bart-turczynski/rurl/-/raw/{}/.bestpractices.json"


class BadgePagesTest(unittest.TestCase):
    def run_with(self, page, file, *args, branch="main"):
        """Exit code and output; `page` and `file` are data, text or an error."""
        served = {PAGE_URL: page, FILE_URL.format(branch): file}
        self.asked = []

        def fetch(url):
            self.asked.append(url)
            found = served.get(url, urllib.error.URLError("not in this test"))
            if isinstance(found, Exception):
                raise found
            return found if isinstance(found, bytes) else json.dumps(found).encode()

        out = io.StringIO()
        with (
            mock.patch.object(badge, "fetch", fetch),
            mock.patch.object(badge.time, "sleep") as self.sleep,
            contextlib.redirect_stdout(out),
        ):
            code = badge.main(list(args) or ["rurl"])
        return code, out.getvalue()

    def test_equal(self):
        code, out = self.run_with(PAGE, FILE)
        self.assertEqual(code, 0, out)
        self.assertIn("rurl (project 13394, file on main): equal", out)

    def test_different_text(self):
        page = {**PAGE, "description_good_justification": "Old."}
        code, out = self.run_with(page, FILE)
        self.assertEqual(code, 1)
        self.assertIn(
            "  description_good_justification\n"
            "    page: 'Old.'\n    file: 'The README says it.'\n",
            out,
        )
        self.assertIn("1 different\n", out)

    def test_only_in_the_file(self):
        page = {**PAGE, "hardening_status": "?"}
        del page["hardening_justification"]
        found = badge.differences(page, FILE)
        self.assertEqual(
            found,
            [
                ("hardening_status", None, "N/A"),
                ("hardening_justification", None, "A library."),
            ],
        )
        # A field the site doesn't know at all is one too.
        self.assertEqual(self.run_with(PAGE, {**FILE, "typo_status": "Met"})[0], 1)

    def test_only_on_the_page(self):
        page = {**PAGE, "governance_status": "Met", "OSPS-BR-01.02_status": 1}
        self.assertEqual(
            badge.differences(page, FILE),
            [
                ("governance_status", "Met", None),
                ("osps_br_01_02_status", "Unmet", None),
            ],
        )
        self.assertEqual(self.run_with(page, FILE)[0], 1)

    def test_null_in_the_file_is_no_answer(self):
        code, out = self.run_with(PAGE, {**FILE, "governance_status": None})
        self.assertEqual(code, 0, out)

    def test_what_the_site_works_out_is_not_compared(self):
        for value in ["?", "Unmet"]:
            file = {**FILE, "achieve_passing_status": value}
            self.assertEqual(badge.differences(PAGE, file), [])

    def test_a_general_field_counts_only_if_the_file_has_it(self):
        self.assertEqual(badge.differences(PAGE, {**FILE, "name": "rurl"}), [])
        self.assertEqual(
            badge.differences(PAGE, {**FILE, "name": "other"}),
            [("name", "rurl", "other")],
        )
        self.assertEqual(
            badge.differences(PAGE, {**FILE, "name": ""}), [("name", "rurl", None)]
        )

    def test_the_edit_form_changes_line_breaks_and_outer_spaces(self):
        page = {**PAGE, "hardening_justification": "One.\r\nTwo."}
        file = {**FILE, "hardening_justification": "One.\nTwo.\n"}
        self.assertEqual(badge.differences(page, file), [])
        file["hardening_justification"] = "One. Two."
        self.assertEqual(len(badge.differences(page, file)), 1)

    def test_no_control_character_reaches_the_terminal(self):
        _, out = self.run_with({**PAGE, "governance_justification": "a\x1b[2Jb"}, FILE)
        self.assertIn(r"a\x1b[2Jb", out)
        self.assertNotIn("\x1b", out)

    def test_could_not_read(self):
        down = urllib.error.URLError("down")
        for name, page, file in [
            ("page down", down, FILE),
            ("file down", PAGE, down),
            ("timeout", TimeoutError("slow"), FILE),
            ("cut off", badge.http.client.IncompleteRead(b""), FILE),
            ("a login page", PAGE, b"<html>Sign in</html>"),
            ("not text", b"\xff\xfe\xfa", FILE),
            ("a list", [PAGE], FILE),
            ("another number", {**PAGE, "id": 1}, FILE),
            ("no answers", {"id": 13394, "repo_url": PAGE["repo_url"]}, FILE),
            ("another project", {**PAGE, "repo_url": "https://x.org/pslr"}, FILE),
            ("not a text", PAGE, {**FILE, "hardening_status": 3}),
            ("two names", PAGE, {**FILE, "OSPS-AC-01.01_status": "Unmet"}),
            ("twice", PAGE, b'{"test_status": "Met", "test_status": "Unmet"}'),
        ]:
            with self.subTest(name):
                code, out = self.run_with(page, file)
                self.assertEqual(code, 2)
                self.assertIn("COULDN'T READ", out)

    def test_one_unread_page_does_not_hide_the_others(self):
        page = {**PAGE, "governance_status": "Met"}
        code, out = self.run_with(page, FILE, "pslr", "rurl")
        self.assertEqual(code, 2)
        self.assertIn("  governance_status\n", out)
        self.assertIn("0 equal, 1 different, 1 couldn't be read", out)
        # Once per address, and a pause between two pages.
        self.assertEqual(len(self.asked), len(set(self.asked)))
        self.sleep.assert_called_once_with(badge.PAUSE)

    def test_a_given_branch(self):
        code, out = self.run_with(
            PAGE, FILE, "rurl@release/4.0.0", branch="release/4.0.0"
        )
        self.assertEqual(code, 0, out)

    def test_one_request_per_page(self):
        code, out = self.run_with(PAGE, FILE, "rurl", "rurl@main", "rurl@other")
        self.assertEqual(code, 2)
        self.assertEqual(self.asked.count(PAGE_URL), 1)
        self.assertIn("1 equal, 0 different, 1 couldn't be read", out)
        # A page that is down isn't asked for again either.
        self.run_with(urllib.error.URLError("down"), FILE, "rurl", "rurl@other")
        self.assertEqual(self.asked.count(PAGE_URL), 1)

    def test_names(self):
        self.assertEqual(badge.wanted("rseo"), ("seor", "main"))
        for text in ["nothing", "rurl@", "@main"]:
            with (
                self.subTest(text),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as stop,
            ):
                badge.main([text])
            self.assertEqual(stop.exception.code, 2)

    def test_requests_say_nothing_about_who_asks(self):
        with mock.patch.object(badge.urllib.request, "urlopen") as opened:
            badge.fetch(PAGE_URL)
        request = opened.call_args.args[0]
        self.assertEqual(request.headers, {"User-agent": "Mozilla/5.0 (compatible)"})


if __name__ == "__main__":
    unittest.main()
