import sys
import unittest
from pathlib import Path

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
