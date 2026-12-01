import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_file_references.py"


class FileReferenceTests(unittest.TestCase):
    def run_checker(self, config, *options):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *options, str(config)],
            capture_output=True,
            text=True,
            cwd="/",
            check=False,
        )

    def test_summary_counts_occurrences_and_distinct_literal_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.txt").touch()
            (root / "b.txt").touch()
            config = root / "opencode.json"
            config.write_text(json.dumps({
                "nested": ["{file:a.txt} {file:b.txt}", {"x": "{file:a.txt}"}],
                "{file:ignored}": "{file:} {file:unfinished",
            }), encoding="utf-8")
            result = self.run_checker(config, "--summary")
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (0, "OK: 3 referências literais, 2 caminhos distintos\n", ""))

    def test_summary_zero_references(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "opencode.json"
            config.write_text(json.dumps([None, "{file:}", "{env:HOME}"]), encoding="utf-8")
            result = self.run_checker(config, "--summary")
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (0, "OK: 0 referências literais, 0 caminhos distintos\n", ""))

    def test_summary_preserves_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "opencode.json"
            for content in ('{"x": "{file:missing} {file:missing}"}', "{", None):
                if content is not None:
                    config.write_text(content, encoding="utf-8")
                else:
                    config.unlink()
                normal = self.run_checker(config)
                summary = self.run_checker(config, "--summary")
                self.assertIn(normal.returncode, (1, 2))
                self.assertEqual((summary.returncode, summary.stdout, summary.stderr),
                                 (normal.returncode, normal.stdout, normal.stderr))

    def test_summary_and_quiet_conflict_in_both_orders(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "opencode.json"
            config.write_text("{}", encoding="utf-8")
            for options in (("--summary", "--quiet"), ("--quiet", "--summary")):
                result = self.run_checker(config, *options)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("not allowed with argument", result.stderr)

    def test_existing_nested_multiple_references_relative_to_config(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.txt").write_text("a", encoding="utf-8")
            (root / "b.txt").write_text("b", encoding="utf-8")
            config = root / "opencode.json"
            config.write_text(json.dumps({"nested": ["x {file:a.txt} {file:b.txt}"]}), encoding="utf-8")
            result = self.run_checker(config)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "OK: referências literais verificadas\n")
            self.assertEqual(result.stderr, "")
            quiet = self.run_checker(config, "--quiet")
            self.assertEqual(quiet.returncode, 0, quiet.stderr)
            self.assertEqual(quiet.stdout, "")
            self.assertEqual(quiet.stderr, "")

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
            quiet = self.run_checker(config, "--quiet")
            self.assertEqual(quiet.returncode, result.returncode)
            self.assertEqual(quiet.stdout, result.stdout)
            self.assertEqual(quiet.stderr, result.stderr)

    def test_invalid_or_missing_json_has_distinct_error(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "opencode.json"
            result = self.run_checker(config)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("CONFIG_ERROR", result.stderr)
            quiet = self.run_checker(config, "--quiet")
            self.assertEqual((quiet.returncode, quiet.stdout, quiet.stderr),
                             (result.returncode, result.stdout, result.stderr))
            config.write_text("{", encoding="utf-8")
            result = self.run_checker(config)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("CONFIG_ERROR", result.stderr)
            quiet = self.run_checker(config, "--quiet")
            self.assertEqual((quiet.returncode, quiet.stdout, quiet.stderr),
                             (result.returncode, result.stdout, result.stderr))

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
