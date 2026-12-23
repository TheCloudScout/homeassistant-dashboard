import contextlib
import io
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import export_ha  # noqa: E402


class FormValuesTests(unittest.TestCase):
    def test_form_values_recurses_into_sections(self):
        schema = [
            {"name": "query", "description": {"suggested_value": "SELECT 1"}},
            {"name": "column", "default": "x"},
            {"name": "advanced_options", "type": "expandable", "schema": [
                {"name": "unit_of_measurement", "description": {"suggested_value": "%"}},
                {"name": "value_template"},
            ]},
        ]
        self.assertEqual(export_ha.form_values(schema), {
            "query": "SELECT 1", "column": "x",
            "advanced_options": {"unit_of_measurement": "%", "value_template": None}})

    def test_form_values_redacts_credentials(self):
        schema = [
            {"name": "resource", "description": {"suggested_value": "https://example.org"}},
            {"name": "auth", "type": "expandable", "schema": [
                {"name": "username", "description": {"suggested_value": "me"}},
                {"name": "password", "selector": {"text": {"type": "password"}}, "description": {"suggested_value": "pw"}},
                {"name": "pin", "selector": {"text": {"type": "password"}}, "description": {"suggested_value": "1234"}},
            ]},
            {"name": "headers", "description": {"suggested_value": {"Authorization": "Bearer x"}}},
        ]
        self.assertEqual(export_ha.form_values(schema), {
            "resource": "https://example.org",
            "auth": {"username": "<REDACTED>", "password": "<REDACTED>", "pin": "<REDACTED>"},
            "headers": "<REDACTED>"})


if __name__ == "__main__":
    unittest.main()


class TokenTests(unittest.TestCase):
    """Where main() gets its token: --token / HA_TOKEN first, else a short-lived one from tools/ha.py."""

    def run_main(self, argv, helper_token):
        exported = []
        helper = types.SimpleNamespace(token=helper_token)
        self.err = io.StringIO()
        with mock.patch.dict(sys.modules, {"ha": helper}), mock.patch.dict(os.environ, {}, clear=True), \
                mock.patch.object(export_ha, "export", lambda url, token, out, literals: exported.append((url, token)) or 0), \
                mock.patch.object(export_ha.scrub, "literals_or_exit", lambda *a: {}), \
                contextlib.redirect_stderr(self.err):
            code = export_ha.main(argv)
        return code, exported

    def test_without_a_token_the_keychain_helper_supplies_one(self):
        # The helper must be asked about the same server the export talks to.
        code, exported = self.run_main(["--url", "http://ha.example:8123"], lambda: "SHORT for " + os.environ["HA_URL"])
        self.assertEqual((code, exported), (0, [("http://ha.example:8123", "SHORT for http://ha.example:8123")]))

    def test_an_explicit_token_wins_over_the_helper(self):
        def helper_must_not_be_used():
            raise AssertionError("helper asked for a token")
        code, exported = self.run_main(["--url", "http://ha.example:8123", "--token", "LONG"], helper_must_not_be_used)
        self.assertEqual((code, exported), (0, [("http://ha.example:8123", "LONG")]))

    def test_no_token_and_no_keychain_says_what_to_set(self):
        # Off macOS the helper can't run (/usr/bin/security is missing): say so instead of a traceback.
        def no_keychain():
            raise FileNotFoundError(2, "No such file or directory", "/usr/bin/security")
        with self.assertRaises(SystemExit) as caught:
            self.run_main(["--url", "http://ha.example:8123"], no_keychain)
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("HA_TOKEN", self.err.getvalue())

