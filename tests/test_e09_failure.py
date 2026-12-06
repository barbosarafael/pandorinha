import importlib.util
import unittest
from pathlib import Path
from unittest.mock import Mock


spec = importlib.util.spec_from_file_location(
    "flow_e09", Path(__file__).resolve().parents[1] / "scripts" / "run_e08.py"
)
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


class ControlledFailureTest(unittest.TestCase):
    def test_automated_commit_uses_repository_owner_identity(self):
        self.assertEqual(flow.COMMIT_NAME, "Rafael Barbosa")
        self.assertEqual(flow.COMMIT_EMAIL, "lul.rafaelbarbosa@gmail.com")

    def test_unresolved_test_failure_stops_after_one_correction(self):
        execute = Mock(return_value={"status": "falha", "etapa": "testes",
                                     "motivo": "teste controlado falhou"})
        result = flow.correct_until_ready(execute)
        self.assertEqual(execute.call_count, 2)  # E3-T3: uma correção por task
        self.assertEqual(result["status"], "falha")
        self.assertEqual(result["correcoes"], 1)
        self.assertEqual(result["etapa"], "testes")
        self.assertIn("teste controlado falhou", result["motivo"])


if __name__ == "__main__":
    unittest.main()
