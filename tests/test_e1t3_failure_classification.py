"""E1-T3: só defeito concreto abre correção; falha operacional encerra sem gastar rodada."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from test_e1t2b_termination import MainHarness, flow

REPORT = ".pandorinha-resultado.json"
TERMINAL_CODES = ("OPENCODE_RUN_FAILED", "OPENCODE_REPORT_INVALID", "OPENCODE_EXECUTION_FAILED",
                  "VALIDATION_TIMEOUT", "VALIDATION_EXECUTION_FAILED", "VALIDATION_INSTALL_FAILED")


def reporting(*reports, code=0):
    """run_opencode falso: escreve cada relatório em sequência no workspace."""
    calls = []

    def fake(workspace, prompt, session, *args, **kwargs):
        report = reports[len(calls)]
        calls.append(prompt)
        target = Path(workspace) / REPORT
        if isinstance(report, dict):
            target.write_text(json.dumps(report))
        elif report == "dir":
            target.mkdir()
        elif report is not None:
            target.write_text(report)
        return "ses_test", code
    fake.calls = calls
    return fake


FAIL_TESTS = {"status": "falha", "etapa": "testes", "motivo": "teste x falhou"}
SUCCESS = {"status": "sucesso", "etapa": "testes", "motivo": "ok"}


class TerminalFailureTests(unittest.TestCase):
    def run_main(self, developer, validations=None):
        with tempfile.TemporaryDirectory() as tmp:
            harness = MainHarness(self, Path(tmp))
            harness.developer.side_effect = developer
            if validations is not None:
                harness.validations.side_effect = validations
            result = harness.main(self)
            return result, harness

    def assert_terminal(self, result, harness, code, calls=1, rounds=0):
        self.assertEqual(result["status"], "falha")
        self.assertEqual(result["codigo"], code)
        self.assertEqual(result["motivo"], flow.INFRASTRUCTURE_MESSAGES[code])
        self.assertEqual(result["rodadas_correcao"], rounds)
        self.assertEqual(harness.developer.call_count, calls)
        self.assertEqual(harness.published(), [])
        self.assertTrue(result["falhas"])

    def test_every_terminal_code_has_message(self):
        for code in TERMINAL_CODES:
            self.assertIn(code, flow.INFRASTRUCTURE_MESSAGES)

    def test_preflight_failure_never_calls_developer(self):
        for target, code in (("check_infrastructure", "INFRA_DOCKER_UNAVAILABLE"),
                             ("install_base", "INFRA_INSTALL_FAILED")):
            with self.subTest(target), tempfile.TemporaryDirectory() as tmp:
                harness = MainHarness(self, Path(tmp))
                with patch.object(flow, target, side_effect=flow.infrastructure_failure(code)):
                    result = harness.main(self)
                harness.developer.assert_not_called()
                self.assertEqual(harness.published(), [])
                self.assertEqual(result["codigo"], code)
                self.assertEqual(result["etapa"], "preparação")

    def test_provider_unavailable_exit_code_is_terminal(self):
        result, harness = self.run_main(reporting(SUCCESS, code=1))
        self.assert_terminal(result, harness, "OPENCODE_RUN_FAILED")
        self.assertEqual(result["etapa"], "execução")
        self.assertIn("exit status 1", result["falhas"][0]["motivo"])

    def test_opencode_oserror_is_terminal(self):
        result, harness = self.run_main(OSError("sem processo"))
        self.assert_terminal(result, harness, "OPENCODE_RUN_FAILED")

    def test_inconclusive_report_is_terminal(self):
        for report in (None, "{inválido", "dir", json.dumps({"status": "sucesso"}),
                       json.dumps({"status": "falha", "etapa": "CI", "motivo": "x"})):
            with self.subTest(report=report):
                result, harness = self.run_main(reporting(report))
                self.assert_terminal(result, harness, "OPENCODE_REPORT_INVALID")

    def test_execution_stage_failure_is_terminal(self):
        result, harness = self.run_main(reporting(
            {"status": "falha", "etapa": "execução", "motivo": "provedor indisponível"}))
        self.assert_terminal(result, harness, "OPENCODE_EXECUTION_FAILED")
        self.assertEqual(result["falhas"][0]["motivo"], "provedor indisponível")

    def test_code_defect_triggers_correction_and_publishes(self):
        developer = reporting(FAIL_TESTS, SUCCESS)
        with tempfile.TemporaryDirectory() as tmp:
            harness = MainHarness(self, Path(tmp))
            harness.developer.side_effect = developer
            with patch.object(flow, "sync_workspace"), patch.object(flow, "run_staging_git"), \
                    patch.object(flow, "wait_checks"), \
                    patch.object(flow.subprocess, "run",
                                 return_value=subprocess.CompletedProcess([], 1, "", "")), \
                    harness.stack:
                flow.main()
            result = json.loads((Path(tmp) / "result").read_text())
            self.assertEqual(len(harness.published()), 1)
        self.assertEqual(result["status"], "sucesso")
        self.assertEqual(result["rodadas_correcao"], 1)
        self.assertEqual(len(developer.calls), 2)
        self.assertIn("teste x falhou", developer.calls[1])

    def test_operational_failure_during_correction_keeps_round_count(self):
        result, harness = self.run_main(reporting(FAIL_TESTS, None))
        self.assert_terminal(result, harness, "OPENCODE_REPORT_INVALID", calls=2, rounds=1)
        self.assertEqual(result["etapa"], "correção")

    def test_operational_failure_after_ci_failure_keeps_round_count_and_no_push(self):
        developer = reporting(SUCCESS, SUCCESS, code=0)

        def run_opencode(*args, **kwargs):
            outcome = developer(*args, **kwargs)
            if len(developer.calls) == 2:
                return outcome[0], 1
            return outcome

        with tempfile.TemporaryDirectory() as tmp:
            harness = MainHarness(self, Path(tmp))
            harness.developer.side_effect = run_opencode
            with patch.object(flow, "sync_workspace"), \
                    patch.object(flow, "run_staging_git") as git, \
                    patch.object(flow, "wait_checks", side_effect=flow.CICheckFailed("test falhou")), \
                    patch.object(flow.subprocess, "run",
                                 return_value=subprocess.CompletedProcess([], 1, "", "")):
                result = harness.main(self)
            pushes = [c for c in git.call_args_list if c.args and c.args[0] == "push"]
        self.assertEqual(pushes, [])
        self.assertEqual(result["codigo"], "OPENCODE_RUN_FAILED")
        self.assertEqual(result["rodadas_correcao"], 1)
        self.assertEqual(len(developer.calls), 2)

    def test_terminal_validation_failure_stops_flow(self):
        failure = {"status": "falha", "etapa": "testes", "motivo": "excedeu 600 segundos",
                   "codigo": "VALIDATION_TIMEOUT"}
        result, harness = self.run_main(
            reporting(SUCCESS),
            validations=lambda outcome, *a, **k: failure if outcome["status"] == "sucesso" else outcome)
        self.assert_terminal(result, harness, "VALIDATION_TIMEOUT")
        self.assertEqual(result["falhas"][0]["motivo"], "excedeu 600 segundos")


class ValidationClassificationTests(unittest.TestCase):
    def validate(self, command, bounded=None, cleanup_code=0):
        archive = MagicMock()
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(flow, "run_with_bounded_output", side_effect=bounded), \
                patch.object(flow.subprocess, "run",
                             return_value=subprocess.CompletedProcess([], cleanup_code)):
            try:
                return flow._run_validations(Path(tmp), archive, 0, Path(tmp),
                                             commands=[("/workspace/chat", command)])
            except flow.HostFailure as exc:
                return exc

    def test_timeout_is_operational(self):
        for command in (("npm", "test"), ("npm", "ci")):
            with self.subTest(command):
                outcome = self.validate(command, subprocess.TimeoutExpired("x", 600))
                self.assertEqual(outcome["codigo"], "VALIDATION_TIMEOUT")

    def test_timeout_with_cleanup_failure_keeps_cleanup_code(self):
        outcome = self.validate(("npm", "test"), subprocess.TimeoutExpired("x", 600), cleanup_code=1)
        self.assertEqual(outcome.codigo, "VALIDATION_CLEANUP_FAILED")

    def test_capture_error_is_operational(self):
        outcome = self.validate(("npm", "test"), OSError("sem docker"))
        self.assertEqual(outcome["codigo"], "VALIDATION_EXECUTION_FAILED")

    def test_npm_ci_exit_code_is_install_failure(self):
        outcome = self.validate(("npm", "ci"), lambda args: (subprocess.CompletedProcess(args, 1), b"", None))
        self.assertEqual(outcome["codigo"], "VALIDATION_INSTALL_FAILED")

    def test_other_command_exit_code_is_correctable(self):
        outcome = self.validate(("npm", "test"), lambda args: (subprocess.CompletedProcess(args, 17), b"", None))
        self.assertEqual(outcome["status"], "falha")
        self.assertNotIn("codigo", outcome)


class PackageChangeTests(unittest.TestCase):
    FAILURE = {"status": "falha", "etapa": "testes", "motivo": "npm ci falhou",
               "codigo": "VALIDATION_INSTALL_FAILED"}

    def apply(self, change=None, repo=True):
        with tempfile.TemporaryDirectory() as tmp:
            workspace, base = Path(tmp) / "workspace", Path(tmp) / "repo"
            for root in (workspace, base):
                (root / "chat").mkdir(parents=True)
                (root / "chat/package.json").write_text("{}")
                (root / "chat/package-lock.json").write_text("{}")
            if change:
                change(workspace / "chat")
            with patch.object(flow, "run_validations", return_value=dict(self.FAILURE)):
                return flow.apply_validations(SUCCESS, workspace, MagicMock(), 0,
                                              base if repo else None)

    def test_unchanged_packages_keep_operational_code(self):
        self.assertEqual(self.apply()["codigo"], "VALIDATION_INSTALL_FAILED")

    def test_without_reference_keeps_operational_code(self):
        self.assertEqual(self.apply(lambda chat: (chat / "package.json").write_text("[]"),
                                    repo=False)["codigo"], "VALIDATION_INSTALL_FAILED")

    def test_changed_packages_are_correctable(self):
        changes = {
            "lock alterado": lambda chat: (chat / "package-lock.json").write_text('{"x":1}'),
            "package removido": lambda chat: (chat / "package.json").unlink(),
            "package virou diretório": lambda chat: ((chat / "package.json").unlink(),
                                                     (chat / "package.json").mkdir()),
        }
        for name, change in changes.items():
            with self.subTest(name):
                outcome = self.apply(change)
                self.assertEqual(outcome["status"], "falha")
                self.assertNotIn("codigo", outcome)


if __name__ == "__main__":
    unittest.main()
