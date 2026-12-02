import importlib.util
import json
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("validation_flow", Path(__file__).resolve().parents[1] / "scripts/run_e08.py")
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


class ValidationTests(unittest.TestCase):
    def test_commands_are_sequential_restricted_and_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = flow.ReportArchive(root / "archive", str(uuid.uuid4()))
            calls = []

            def fake_run(args, **kwargs):
                calls.append(args)
                return subprocess.CompletedProcess(args, 0)

            with patch.object(flow.subprocess, "run", side_effect=fake_run):
                result = flow.run_validations(root, archive, 0)
            self.assertEqual(result["status"], "sucesso")
            records = json.loads((archive.directory / "validacoes-0.json").read_text())
            self.assertEqual([r["comando"] for r in records], [
                ["python3", "-m", "unittest", "discover", "-s", "tests"],
                ["npm", "ci"], ["npm", "test"], ["npm", "run", "build"]])
            self.assertEqual(len(calls), 4)
            for call, record in zip(calls, records):
                self.assertEqual(record["codigo_saida"], 0)
                self.assertGreaterEqual(record["duracao_segundos"], 0)
                self.assertIn("--read-only", call)
                self.assertIn("--cap-drop", call)
                self.assertNotIn("/data", " ".join(call))
                self.assertNotIn("docker.sock", " ".join(call))
                self.assertNotIn("volume", " ".join(call))
            self.assertEqual((archive.directory / "validacoes-0.json").stat().st_mode & 0o777, 0o600)

    def test_failure_and_execution_error_block_success_and_are_preserved(self):
        for failure in (subprocess.CompletedProcess([], 17), OSError("docker indisponível")):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                archive = flow.ReportArchive(root / "archive", str(uuid.uuid4()))
                with patch.object(flow.subprocess, "run", side_effect=[failure] if not isinstance(failure, Exception) else failure) as run:
                    result = flow.run_validations(root, archive, 1)
                self.assertEqual(result["status"], "falha")
                self.assertEqual(result["etapa"], "testes")
                self.assertEqual(run.call_count, 1)
                records = json.loads((archive.directory / "validacoes-1.json").read_text())
                self.assertEqual(len(records), 1)
                self.assertEqual(records[0]["codigo_saida"], 17 if not isinstance(failure, Exception) else None)
                self.assertGreaterEqual(records[0]["duracao_segundos"], 0)

    def test_agent_failure_is_not_overridden_by_validation(self):
        failure = {"status": "falha", "etapa": "revisão", "motivo": "bloqueio ECC"}
        with patch.object(flow, "run_validations") as validate:
            self.assertEqual(flow.apply_validations(failure, Path("/tmp"), None, 0), failure)
            validate.assert_not_called()

    def test_agent_success_cannot_override_failed_validation(self):
        agent = {"status": "sucesso", "etapa": "testes", "motivo": "tudo passou"}
        failure = {"status": "falha", "etapa": "testes", "motivo": "exit 1"}
        with patch.object(flow, "run_validations", return_value=failure):
            self.assertEqual(flow.apply_validations(agent, Path("/tmp"), None, 0), failure)


if __name__ == "__main__":
    unittest.main()
