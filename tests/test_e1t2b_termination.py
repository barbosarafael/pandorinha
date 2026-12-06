import contextlib
import importlib.util
import json
import os
import signal
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


spec = importlib.util.spec_from_file_location(
    "e1t2b_flow", Path(__file__).resolve().parents[1] / "scripts" / "run_e08.py"
)
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


DEMAND = ("## Resultado esperado\nR\n\n## Fora do escopo\nF\n\n"
          "## Critérios de aceite\nC1. exporta CSV\nC2. botão visível")
# Plano aprovado de uma task: testes anteriores ao E2-T2 não exercitam o PM.
PLAN = [{"id": "T1", "titulo": "Tarefa", "objetivo": "o", "escopo": "e", "criterios": ["c"],
         "dependencias": [], "atende": ["C1", "C2"], "complexidade": "baixa"}]
# E2-T3: plan_demand devolve o plano e as orientações do arquiteto.
PLANNED = (PLAN, "orientações do arquiteto")
APPROVED_REVIEW = {"parecer": "APROVADO", "motivo": "ok", "achados": []}


def terminate_self(*args, **kwargs):
    os.kill(os.getpid(), signal.SIGTERM)


class MainHarness:
    """Run main() with host side effects mocked; returns the result file."""

    def __init__(self, test, root, plan=True, criteria="2"):
        self.root = root
        demand = root / "demand"
        demand.write_text(DEMAND)
        self.argv = ["flow", "--branch", "chat/teste", "--title", "Teste", "--criteria-count", criteria,
                     "--demand", str(demand), "--result", str(root / "result")]
        self.stack = contextlib.ExitStack()
        enter = self.stack.enter_context
        enter(patch("sys.argv", self.argv))
        enter(patch.object(flow.Path, "home", return_value=root))
        enter(patch.object(flow, "prepare_base"))
        enter(patch.object(flow, "check_infrastructure"))
        enter(patch.object(flow, "install_base"))
        if plan:
            enter(patch.object(flow, "plan_demand", return_value=PLANNED))
        self.progress = enter(patch.object(flow, "progress"))
        # E3-T1: o repo falso não tem Git; por padrão toda task alterou arquivos.
        self.changes = enter(patch.object(flow, "has_changes", return_value=True))
        self.run = enter(patch.object(flow, "run", side_effect=self.clone))
        self.developer = enter(patch.object(flow, "run_opencode"))
        self.validations = enter(patch.object(flow, "apply_validations",
                                              side_effect=lambda outcome, *a, **k: outcome))
        # E3-T2: o repo falso não tem Git; por padrão o revisor independente aprova.
        self.review = enter(patch.object(flow, "review_task", return_value=APPROVED_REVIEW))
        self.previous = signal.getsignal(signal.SIGTERM)
        test.addCleanup(signal.signal, signal.SIGTERM, self.previous)

    @staticmethod
    def clone(*args, **kwargs):
        if args[:2] == ("git", "clone"):
            Path(args[-1]).mkdir()

    def main(self, test):
        with self.stack:
            with test.assertRaises(SystemExit):
                flow.main()
        return json.loads((self.root / "result").read_text())

    def published(self):
        return [c for c in self.run.call_args_list if c.args and c.args[0] == "sh"]


class TerminationTests(unittest.TestCase):
    def test_opencode_timeout_is_terminal_without_correction_or_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            harness = MainHarness(self, Path(tmp))
            harness.developer.side_effect = flow.infrastructure_failure("OPENCODE_TIMEOUT")
            result = harness.main(self)
            harness.developer.assert_called_once()
            self.assertEqual(harness.published(), [])
        self.assertEqual(result["status"], "falha")
        self.assertEqual(result["codigo"], "OPENCODE_TIMEOUT")
        self.assertEqual(result["etapa"], "execução")
        self.assertEqual(result["rodadas_correcao"], 0)

    def test_sigterm_records_result_and_ignores_repeated_signals(self):
        with tempfile.TemporaryDirectory() as tmp:
            harness = MainHarness(self, Path(tmp))
            harness.developer.side_effect = terminate_self

            def progress(stage, state="iniciada", round_number=None, task=None):
                if state == "falhou":
                    terminate_self()  # second SIGTERM must not cut result writing

            harness.progress.side_effect = progress
            result = harness.main(self)
            harness.developer.assert_called_once()
            self.assertEqual(harness.published(), [])
        self.assertEqual(result["status"], "falha")
        self.assertEqual(result["codigo"], "EXECUTION_TERMINATED")
        self.assertEqual(result["motivo"], flow.INFRASTRUCTURE_MESSAGES["EXECUTION_TERMINATED"])

    def test_sigterm_during_publication_keeps_stage_without_claiming_no_pr(self):
        with tempfile.TemporaryDirectory() as tmp:
            harness = MainHarness(self, Path(tmp))
            with patch.object(flow, "correct_until_ready",
                              return_value={"status": "sucesso", "etapa": "testes",
                                            "motivo": "ok", "rodadas_correcao": 0}), \
                    patch.object(flow, "sync_workspace"), \
                    patch.object(flow, "run_staging_git"), \
                    patch.object(flow.subprocess, "run",
                                 return_value=subprocess.CompletedProcess([], 1)):
                harness.run.side_effect = lambda *a, **k: (
                    terminate_self() if a and a[0] == "sh" else harness.clone(*a))
                result = harness.main(self)
        self.assertEqual(result["codigo"], "EXECUTION_TERMINATED")
        self.assertEqual(result["etapa"], "publicação")
        self.assertNotIn("pr", result)
        self.assertEqual(result["motivo"], flow.INFRASTRUCTURE_MESSAGES["EXECUTION_TERMINATED"])

    def test_late_sigterm_after_success_does_not_prevent_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            harness = MainHarness(self, Path(tmp))
            with patch.object(flow, "correct_until_ready",
                              return_value={"status": "sucesso", "etapa": "testes",
                                            "motivo": "ok", "rodadas_correcao": 0}), \
                    patch.object(flow, "sync_workspace"), \
                    patch.object(flow, "run_staging_git"), \
                    patch.object(flow, "wait_checks"), \
                    patch.object(flow.subprocess, "run",
                                 return_value=subprocess.CompletedProcess([], 1, "", "")), \
                    patch.object(flow.ReportArchive, "write_result", side_effect=terminate_self), \
                    harness.stack:
                flow.main()
            result = json.loads((Path(tmp) / "result").read_text())
        self.assertEqual(result["status"], "sucesso")

    def test_validation_container_removed_on_any_exception(self):
        removed = []

        def run(args, **kwargs):
            removed.append(args)
            return subprocess.CompletedProcess(args, 0)

        archive = MagicMock()
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(flow, "run_with_bounded_output",
                             side_effect=flow.HostFailure("EXECUTION_TERMINATED", "x")) as bounded, \
                patch.object(flow.subprocess, "run", run):
            with self.assertRaises(flow.HostFailure):
                flow._run_validations(Path(tmp), archive, 0, Path(tmp),
                                      commands=[("/workspace", ("npm", "test"))])
        name = bounded.call_args.args[0][bounded.call_args.args[0].index("--name") + 1]
        self.assertEqual(removed, [["docker", "rm", "-f", name]])
        records = archive.write_validations.call_args.args[1]
        self.assertNotIn("timeout", records[0])


if __name__ == "__main__":
    unittest.main()
