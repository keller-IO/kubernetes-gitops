import importlib.util
from pathlib import Path
import sys
import unittest


class CollectorTests(unittest.TestCase):
    def module(self):
        path = Path(__file__).with_name("collect_reports.py")
        self.assertTrue(path.exists(), "Source report collector is missing")
        spec = importlib.util.spec_from_file_location("ruphish_collector", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_preserves_nonzero_audit_status_and_json(self):
        status, data = self.module().execute_json([
            sys.executable, "-c", 'import sys; print(\'{"findings":1}\'); sys.exit(1)'
        ])
        self.assertEqual(1, status)
        self.assertEqual({"findings": 1}, data)

    def test_invalid_or_empty_json_is_not_a_clean_audit(self):
        for output in ("", "not-json", "[]"):
            with self.subTest(output=output), self.assertRaises(ValueError):
                self.module().execute_json([
                    sys.executable, "-c", f"print({output!r})"
                ])

    def test_jsonl_preserves_diagnostics_and_rejects_nonobjects(self):
        module = self.module()
        self.assertEqual([{"level": "warning"}, {"level": "error"}],
                         module.parse_json_lines('{"level":"warning"}\n{"level":"error"}\n'))
        self.assertEqual([], module.parse_json_lines(""))
        for text in ("not-json", "[]"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                module.parse_json_lines(text)


if __name__ == "__main__":
    unittest.main()
