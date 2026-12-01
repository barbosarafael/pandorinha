import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_file_references.py"


class FileReferenceTests(unittest.TestCase):
    def run_checker(self, config):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(config)],
            capture_output=True,
            text=True,
            cwd="/",
            check=False,
        )

    def test_existing_nested_multiple_references_relative_to_config(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.txt").write_text("a", encoding="utf-8")
            (root / "b.txt").write_text("b", encoding="utf-8")
            config = root / "opencode.json"
            config.write_text(json.dumps({"nested": ["x {file:a.txt} {file:b.txt}"]}), encoding="utf-8")
            result = self.run_checker(config)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_reference_is_identifiable_and_directory_is_not_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "dir").mkdir()
            config = root / "opencode.json"
            config.write_text(json.dumps({"a": "{file:missing.txt}", "b": "{file:dir}"}), encoding="utf-8")
            result = self.run_checker(config)
            self.assertEqual(result.returncode, 1)
            self.assertIn("missing.txt", result.stderr)
            self.assertIn("dir", result.stderr)

    def test_invalid_or_missing_json_has_distinct_error(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "opencode.json"
            self.assertEqual(self.run_checker(config).returncode, 2)
            config.write_text("{", encoding="utf-8")
            self.assertEqual(self.run_checker(config).returncode, 2)

    def test_no_references_and_non_string_values(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "opencode.json"
            config.write_text(json.dumps({"x": [None, 1, True, "{env:HOME}"]}), encoding="utf-8")
            self.assertEqual(self.run_checker(config).returncode, 0)

    def test_deeply_nested_json_does_not_raise_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "opencode.json"
            config.write_text("[" * 2000 + "0" + "]" * 2000, encoding="utf-8")
            result = self.run_checker(config)
            self.assertIn(result.returncode, (0, 2), result.stderr)
            if result.returncode == 2:
                self.assertIn("CONFIG_ERROR", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_nul_path_is_reported_as_invalid_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "opencode.json"
            config.write_text(json.dumps({"x": "{file:a\0b}"}), encoding="utf-8")
            result = self.run_checker(config)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("FILE_NOT_FOUND", result.stderr)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
