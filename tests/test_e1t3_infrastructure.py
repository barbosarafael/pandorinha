import contextlib
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "runtime_infrastructure", Path(__file__).resolve().parents[1] / "scripts/run_e08.py")
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


class RuntimeInfrastructureTests(unittest.TestCase):
    def test_only_docker_spawn_errors_are_classified_at_each_boundary(self):
        for error, code in (
            (FileNotFoundError("SECRET"), "INFRA_DOCKER_MISSING"),
            (PermissionError("SECRET"), "INFRA_DOCKER_EXEC_DENIED"),
        ):
            for boundary in ("execution", "session", "validation"):
                with self.subTest(boundary=boundary, code=code):
                    target = "Popen" if boundary == "execution" else "run"
                    with patch.object(flow.subprocess, target, side_effect=error):
                        with self.assertRaises(flow.HostFailure) as raised:
                            if boundary == "execution":
                                flow.run_opencode(Path("/workspace"), "demand", None)
                            elif boundary == "session":
                                flow.verify_session(Path("/workspace"), "ses_test")
                            else:
                                flow.run_with_bounded_output(["docker", "run"])
                    self.assertEqual(raised.exception.codigo, code)
                    self.assertNotIn("SECRET", str(raised.exception))

    def run_main(self, developer, validation=None, correct=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            demand = root / "demand"
            demand.write_text("demanda")
            order = []

            def clone(*args, **kwargs):
                if args[:2] == ("git", "clone"):
                    Path(args[-1]).mkdir()

            with contextlib.ExitStack() as stack:
                stack.enter_context(patch("sys.argv", [
                    "flow", "--branch", "chat/teste", "--title", "Teste",
                    "--demand", str(demand), "--result", str(root / "result")]))
                stack.enter_context(patch.object(flow.Path, "home", return_value=root))
                stack.enter_context(patch.object(flow, "prepare_base"))
                probe = stack.enter_context(patch.object(
                    flow, "check_infrastructure", side_effect=lambda: order.append("preflight")))
                stack.enter_context(patch.object(flow, "run", side_effect=clone))
                agent = stack.enter_context(patch.object(
                    flow, "run_opencode", side_effect=lambda *a: (order.append("developer"), developer(*a))[1]))
                helper = stack.enter_context(patch.object(
                    flow, "correct_until_ready", wraps=correct or flow.correct_until_ready))
                publish = stack.enter_context(patch.object(flow, "sync_workspace"))
                checks = stack.enter_context(patch.object(flow, "wait_checks"))
                if validation:
                    stack.enter_context(patch.object(flow, "run_validations", side_effect=validation))
                with self.assertRaises(SystemExit):
                    flow.main()
                probe.assert_called_once()
                publish.assert_not_called()
                checks.assert_not_called()
            result = json.loads((root / "result").read_text())
            archived = list((root / ".local/state/pandorinha/e08").glob("*/resultado.json"))
            self.assertEqual(json.loads(archived[0].read_text()), result)
            return result, agent.call_count, helper.call_count, order

    @staticmethod
    def successful_report(workspace, *args):
        (workspace / ".pandorinha-resultado.json").write_text(json.dumps({
            "status": "sucesso", "etapa": "implementação", "motivo": "feito"}))
        return "ses_test", 0

    def test_failure_after_preflight_never_enters_correction(self):
        # Use the real boundary rather than mocking the classified exception.
        real_run_opencode = flow.run_opencode

        def developer(*args):
            with patch.object(flow.subprocess, "Popen", side_effect=FileNotFoundError("SECRET")):
                return real_run_opencode(*args)

        result, calls, corrections, order = self.run_main(developer)
        self.assertEqual(order, ["preflight", "developer"])
        self.assertEqual((calls, corrections), (1, 0))
        self.assertEqual(result["codigo"], "INFRA_DOCKER_MISSING")
        self.assertEqual(result["etapa"], "execução")
        self.assertEqual(result["rodadas_correcao"], 0)
        self.assertNotIn("SECRET", json.dumps(result))

    def test_validation_spawn_failure_preserves_real_stage_and_no_correction(self):
        def validation(*args):
            return flow.run_with_bounded_output(["docker", "run"])

        with patch.object(flow.subprocess, "run", side_effect=PermissionError("SECRET")):
            result, calls, corrections, _ = self.run_main(self.successful_report, validation)
        self.assertEqual((calls, corrections), (1, 0))
        self.assertEqual(result["codigo"], "INFRA_DOCKER_EXEC_DENIED")
        self.assertEqual(result["etapa"], "testes")
        self.assertEqual(result["rodadas_correcao"], 0)

    def test_infrastructure_during_correction_preserves_started_round_without_retry(self):
        real_run_opencode = flow.run_opencode
        calls = 0

        def developer(workspace, *args):
            nonlocal calls
            calls += 1
            if calls == 1:
                (workspace / ".pandorinha-resultado.json").write_text(json.dumps({
                    "status": "falha", "etapa": "implementação", "motivo": "corrigir"}))
                return "ses_test", 0
            with patch.object(flow, "verify_session"), patch.object(
                    flow.subprocess, "Popen", side_effect=PermissionError("SECRET")):
                return real_run_opencode(workspace, *args)

        result, calls, corrections, _ = self.run_main(developer)
        self.assertEqual((calls, corrections), (2, 1))
        self.assertEqual(result["codigo"], "INFRA_DOCKER_EXEC_DENIED")
        self.assertEqual(result["etapa"], "correção")
        self.assertEqual(result["rodadas_correcao"], 1)

    def test_unknown_exit_and_missing_report_are_not_classified_as_infrastructure(self):
        for exit_code in (0, 125, 126, 127):
            with self.subTest(exit_code=exit_code):
                result, calls, _, _ = self.run_main(lambda *a: ("ses_test", exit_code))
                self.assertNotIn("codigo", result)
                self.assertEqual(calls, 3)
                self.assertEqual(result["rodadas_correcao"], 2)

    def test_capture_error_and_timeout_do_not_prove_infrastructure(self):
        with patch.object(flow.select, "poll", side_effect=PermissionError("SECRET")), patch.object(
                flow.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)):
            _, _, error = flow.run_with_bounded_output(["docker", "run"])
        self.assertIsInstance(error, OSError)
        self.assertNotIsInstance(error, flow.HostFailure)
        with patch.object(flow.subprocess, "run", side_effect=subprocess.TimeoutExpired("docker", 600)):
            _, _, error = flow.run_with_bounded_output(["docker", "run"])
        self.assertIsInstance(error, subprocess.TimeoutExpired)

    def test_validation_cleanup_failure_is_safe_and_not_retried(self):
        def validation(*args):
            raise flow.HostFailure("VALIDATION_CLEANUP_FAILED",
                                   "Não foi possível remover o contêiner de validação")
        result, calls, corrections, _ = self.run_main(self.successful_report, validation)
        self.assertEqual((calls, corrections), (1, 0))
        self.assertEqual(result["codigo"], "VALIDATION_CLEANUP_FAILED")
        self.assertEqual(result["etapa"], "testes")
        self.assertEqual(result["rodadas_correcao"], 0)
