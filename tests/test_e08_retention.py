import importlib.util
import json
import os
import tempfile
import unittest
import uuid
from pathlib import Path

spec = importlib.util.spec_from_file_location("retention_flow", Path(__file__).resolve().parents[1] / "scripts/run_e08.py")
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


class RetentionTests(unittest.TestCase):
    def test_controlled_failure_preserves_each_report_and_limits_corrections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_id = str(uuid.uuid4())
            archive = flow.ReportArchive(root / "archive", run_id)
            workspace = root / "workspace"
            workspace.mkdir()
            report = workspace / ".pandorinha-resultado.json"
            calls = []

            def execute(previous):
                number = len(calls)
                calls.append(previous)
                report.write_text(json.dumps({"status": "falha", "etapa": "revisão", "motivo": f"falha {number}"}))
                archive.capture(report, number)
                report.unlink()
                return {"status": "falha", "etapa": "revisão", "motivo": f"falha {number}"}

            result = flow.correct_until_ready(execute)
            archive.write_result(result)
            self.assertEqual(result["rodadas_correcao"], 2)
            self.assertEqual(len(calls), 3)
            for number in range(3):
                saved = archive.directory / f"tentativa-{number}.json"
                self.assertEqual(json.loads(saved.read_text())["motivo"], f"falha {number}")
                self.assertEqual(saved.stat().st_mode & 0o777, 0o600)
            self.assertEqual(archive.directory.stat().st_mode & 0o777, 0o700)
            self.assertEqual(json.loads((archive.directory / "resultado.json").read_text()), result)

    def test_refuses_symlink_and_bounds_retention(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = flow.ReportArchive(root / "archive", str(uuid.uuid4()), limit=2)
            link = root / "link"
            link.symlink_to(root / "missing")
            with self.assertRaises(ValueError):
                archive.capture(link, 0)
            for _ in range(2):
                flow.ReportArchive(root / "archive", str(uuid.uuid4()), limit=2)
            self.assertEqual(len(list((root / "archive").iterdir())), 2)
            self.assertFalse(archive.directory.exists())

    def test_rejects_insecure_archive_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "target").mkdir()
            (root / "archive").symlink_to(root / "target", target_is_directory=True)
            with self.assertRaises((ValueError, OSError)):
                flow.ReportArchive(root / "archive", str(uuid.uuid4()))
