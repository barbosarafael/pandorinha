"""E4-T1: fluxos integrados do host, com o main() real e fakes só nas bordas (tests/e4t1_driver.py).

Docker, OpenCode, rede e gh são fakes; progress, UsageMeter, relatórios, plano, revisão,
git e commits são os componentes reais. Nenhum teste usa o provedor real.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

from test_e1t2b_termination import DEMAND

DRIVER = Path(__file__).with_name("e4t1_driver.py")


class Run:
    """Resultado de uma execução do driver: resultado, eventos do Chat, chamadas e publicações."""

    def __init__(self, completed, root):
        self.code = completed.returncode
        self.result = json.loads((root / "resultado.json").read_text())
        lines = completed.stdout.splitlines()
        self.events = [json.loads(line[len("PANDORINHA_EVENT "):]) for line in lines
                       if line.startswith("PANDORINHA_EVENT ")]
        self.usage = [event for event in self.events if event.get("tipo") == "consumo"]
        calls = root / "state" / "calls.jsonl"
        self.calls = [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []
        publish = root / "state" / "publish.log"
        self.published = publish.read_text().splitlines() if publish.exists() else []
        gh = root / "state" / "gh.log"
        self.gh = gh.read_text().splitlines() if gh.exists() else []
        remote = root / "state" / "remote.git"
        self.pushed = int(subprocess.check_output(
            ["git", "-C", str(remote), "rev-list", "--count", "--branches"], text=True)) if remote.exists() else 0

    def roles(self):
        return [(call["papel"], call["task"]) for call in self.calls]

    def stages(self, state=None):
        return [(e["etapa"], e["estado"], e.get("task")) for e in self.events
                if "etapa" in e and (state is None or e["estado"] == state)]


def run_driver(test, script, criteria=2):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "state").mkdir()
        (root / "demanda.txt").write_text(DEMAND)
        (root / "script.json").write_text(json.dumps(script))
        env = {**os.environ, "HOME": str(root), "TMPDIR": str(root), "PANDORINHA_CHAT_EVENTS": "1",
               "E4T1_STATE": str(root / "state"), "E4T1_SCRIPT": str(root / "script.json"),
               "PYTHONIOENCODING": "utf-8"}
        completed = subprocess.run(
            [sys.executable, str(DRIVER), "--branch", f"chat/demanda-{uuid.uuid4()}", "--title", "Teste",
             "--criteria-count", str(criteria), "--demand", str(root / "demanda.txt"),
             "--result", str(root / "resultado.json")],
            env=env, text=True, capture_output=True, timeout=120)
        run = Run(completed, root)
        run.stderr = completed.stderr
        return run


class SuccessTests(unittest.TestCase):
    def test_single_task_runs_every_agent_once_in_order_and_publishes_once(self):
        run = run_driver(self, {"tasks": ["T1"]})
        self.assertEqual(run.code, 0, run.stderr)
        self.assertEqual(run.roles(), [
            ("pm", None), ("arquiteto", None), ("revisor_plano", None),
            ("desenvolvedor", "T1"), ("gates", "T1"), ("revisor_final", "T1")])
        self.assertEqual((run.result["status"], run.result["etapa"]), ("sucesso", "CI"))
        self.assertEqual(run.result["tasks_concluidas"], ["T1"])
        self.assertEqual(run.result["correcoes"], {"T1": 0})
        self.assertEqual(len(run.published), 1)
        self.assertEqual([u["papel"] for u in run.usage],
                         ["pm", "arquiteto", "revisor_plano", "desenvolvedor", "revisor_final"])

    def test_multiple_tasks_run_in_order_in_new_sessions_with_one_publication(self):
        run = run_driver(self, {"tasks": ["T1", "T2"]})
        self.assertEqual(run.code, 0, run.stderr)
        self.assertEqual(run.roles()[3:], [
            ("desenvolvedor", "T1"), ("gates", "T1"), ("revisor_final", "T1"),
            ("desenvolvedor", "T2"), ("gates", "T2"), ("revisor_final", "T2")])
        devs = [c for c in run.calls if c["papel"] == "desenvolvedor"]
        self.assertEqual([c["continua"] for c in devs], [False, False])
        self.assertNotEqual(devs[0]["sessao"], devs[1]["sessao"])
        self.assertEqual(run.result["tasks_concluidas"], ["T1", "T2"])
        self.assertEqual(run.result["correcoes"], {"T1": 0, "T2": 0})
        self.assertEqual(len(run.published), 1)

    def test_unavailable_metrics_do_not_block_or_appear_as_zero(self):
        run = run_driver(self, {"tasks": ["T1"], "attempts": {"T1": [{"tokens": "ausente"}]}})
        self.assertEqual(run.code, 0, run.stderr)
        self.assertEqual(run.result["status"], "sucesso")
        self.assertEqual([u["papel"] for u in run.usage], ["pm", "arquiteto", "revisor_plano"])
        self.assertEqual(len(run.published), 1)


class CorrectionTests(unittest.TestCase):
    def test_approved_correction_reuses_session_and_reviews_again(self):
        run = run_driver(self, {"tasks": ["T1"], "attempts": {"T1": [{"review": "BLOQUEADO"}, {}]}})
        self.assertEqual(run.code, 0, run.stderr)
        self.assertEqual([r for r in run.roles()[3:]], [
            ("desenvolvedor", "T1"), ("gates", "T1"), ("revisor_final", "T1"),
            ("desenvolvedor", "T1"), ("gates", "T1"), ("revisor_final", "T1")])
        first, second = [c for c in run.calls if c["papel"] == "desenvolvedor"]
        self.assertEqual((first["continua"], second["continua"]), (False, True))
        self.assertEqual(first["sessao"], second["sessao"])
        self.assertEqual((run.result["status"], run.result["rodadas_correcao"]), ("sucesso", 1))
        self.assertEqual(run.result["correcoes"], {"T1": 1})
        correction = [u for u in run.usage if u["papel"] == "correcao"]
        self.assertEqual([(u["task"], u["rodada"]) for u in correction], [("T1", 1)])
        self.assertEqual(len(run.published), 1)

    def test_second_rejection_stops_without_publishing_or_running_next_task(self):
        run = run_driver(self, {"tasks": ["T1", "T2"], "attempts": {
            "T1": [{"review": "BLOQUEADO"}, {"review": "BLOQUEADO"}]}})
        self.assertNotEqual(run.code, 0)
        self.assertEqual(run.result["status"], "falha")
        self.assertEqual(run.result["etapa"], "revisão")
        self.assertEqual(run.result["correcoes"], {"T1": 1})
        self.assertEqual(run.result["rodadas_correcao"], 1)
        self.assertEqual(run.result["tasks_concluidas"], [])
        self.assertNotIn("T2", [call["task"] for call in run.calls])
        self.assertEqual(run.published, [])


class OperationalFailureTests(unittest.TestCase):
    def assert_stopped(self, run, code, roles):
        self.assertNotEqual(run.code, 0)
        self.assertEqual((run.result["status"], run.result.get("codigo")), ("falha", code))
        self.assertEqual(run.roles(), roles)
        self.assertEqual(run.result["rodadas_correcao"], 0)
        self.assertEqual(run.result.get("tasks_concluidas", []), [])
        self.assertEqual(run.published, [])

    def test_unavailable_infrastructure_stops_before_any_agent(self):
        run = run_driver(self, {"tasks": ["T1"], "infra": "INFRA_DOCKER_UNAVAILABLE"})
        self.assert_stopped(run, "INFRA_DOCKER_UNAVAILABLE", [])
        self.assertEqual(run.result["etapa"], "preparação")
        self.assertEqual(run.usage, [])

    def test_invalid_plan_never_reaches_the_developer(self):
        run = run_driver(self, {"tasks": ["T1", "T2"], "pm": "invalido"})
        self.assert_stopped(run, "PLAN_INVALID", [("pm", None)])
        self.assertEqual(run.result["etapa"], "planejamento")

    def test_timeout_is_not_a_defect_and_keeps_partial_usage(self):
        run = run_driver(self, {"tasks": ["T1"], "timeout_s": 1,
                                "attempts": {"T1": [{"dev": "timeout"}]}})
        self.assert_stopped(run, "OPENCODE_TIMEOUT", [
            ("pm", None), ("arquiteto", None), ("revisor_plano", None), ("desenvolvedor", "T1")])
        developer = [u for u in run.usage if u["papel"] == "desenvolvedor"]
        self.assertEqual([u["completo"] for u in developer], [False])

    def test_missing_or_invalid_review_does_not_commit_or_spend_correction(self):
        for verdict in ("ausente", "invalido"):
            with self.subTest(review=verdict):
                run = run_driver(self, {"tasks": ["T1"], "attempts": {"T1": [{"review": verdict}]}})
                self.assert_stopped(run, "OPENCODE_REPORT_INVALID", [
                    ("pm", None), ("arquiteto", None), ("revisor_plano", None),
                    ("desenvolvedor", "T1"), ("gates", "T1"), ("revisor_final", "T1")])
                self.assertEqual(run.result["correcoes"], {"T1": 0})

    def test_developer_error_without_proven_cause_is_operational_not_a_defect(self):
        run = run_driver(self, {"tasks": ["T1"], "attempts": {"T1": [{"dev": "erro"}]}})
        self.assert_stopped(run, "OPENCODE_RUN_FAILED", [
            ("pm", None), ("arquiteto", None), ("revisor_plano", None), ("desenvolvedor", "T1")])
        self.assertEqual(run.result["correcoes"], {"T1": 0})
        failed = [e for e in run.events if e.get("etapa") == "execução" and e["estado"] == "falhou"]
        self.assertEqual([e["causa"] for e in failed], ["operacional"])

    def test_planner_exit_error_stops_before_architect(self):
        run = run_driver(self, {"tasks": ["T1"], "pm": "erro"})
        self.assert_stopped(run, "OPENCODE_RUN_FAILED", [("pm", None)])


FAIL = {"rc": 1, "out": "test\tfail\t1s\thttp://x\n"}
PASS = {"rc": 0, "out": "test\tpass\t1s\thttp://x\n"}
PENDING = {"rc": 8, "out": "test\tpending\t0\thttp://x\n"}
PR = "https://github.com/barbosarafael/pandorinha/pull/1"


class CIAndPublicationTests(unittest.TestCase):
    def ci_run(self, checks, **extra):
        run = run_driver(self, {"tasks": ["T1"], "checks": checks, **extra})
        self.assertEqual(run.result.get("pr") is not None, bool(run.published) and not extra.get("publish_fail"))
        return run

    def test_pending_then_approved_checks_succeed_after_one_publication(self):
        run = self.ci_run([PENDING, PENDING, PASS])
        self.assertEqual(run.code, 0, run.stderr)
        self.assertEqual((run.result["status"], run.result["ci"], run.result["pr"]), ("sucesso", "aprovado", PR))
        self.assertEqual(run.gh.count("pr checks"), 3)
        self.assertEqual((len(run.published), run.pushed), (1, 2))
        self.assertNotIn("correcao", [c["papel"] for c in run.usage])

    def test_failed_check_gets_one_ci_correction_then_approves(self):
        run = self.ci_run([FAIL, PASS])
        self.assertEqual(run.code, 0, run.stderr)
        self.assertEqual((run.result["status"], run.result["ci"]), ("sucesso", "aprovado"))
        self.assertEqual(run.result["correcoes"], {"T1": 0, "ci": 1})
        self.assertEqual([c["papel"] for c in run.calls if c["task"] is None and c["papel"] in ("desenvolvedor", "revisor_final")],
                         ["desenvolvedor", "revisor_final"])
        self.assertEqual(run.gh.count("pr checks"), 2)
        self.assertEqual((len(run.published), run.pushed), (1, 3))  # base + task + correção do CI na mesma branch

    def test_second_ci_failure_stops_without_another_correction(self):
        run = self.ci_run([FAIL, FAIL])
        self.assertNotEqual(run.code, 0)
        self.assertEqual((run.result["status"], run.result["etapa"], run.result["ci"]), ("falha", "CI", "reprovado"))
        self.assertEqual(run.result["correcoes"], {"T1": 0, "ci": 1})
        self.assertEqual(run.result["pr"], PR)
        self.assertEqual(run.gh.count("pr checks"), 2)
        self.assertEqual((len(run.published), run.pushed), (1, 3))

    def test_checks_pending_until_the_deadline_are_not_success_and_spend_no_correction(self):
        run = self.ci_run([PENDING])
        self.assertNotEqual(run.code, 0)
        self.assertEqual((run.result["status"], run.result["ci"], run.result["codigo"]), ("falha", "pendente", "CI_TIMEOUT"))
        self.assertEqual(run.result["correcoes"], {"T1": 0})
        self.assertEqual(run.result["pr"], PR)
        self.assertEqual((len(run.published), run.pushed), (1, 2))

    def test_ambiguous_check_response_is_unconfirmed_and_spends_no_correction(self):
        run = self.ci_run([{"rc": 0, "out": "resposta inesperada"}])
        self.assertEqual((run.result["status"], run.result["ci"], run.result["codigo"]),
                         ("falha", "nao_confirmado", "CI_UNCONFIRMED"))
        self.assertEqual(run.result["correcoes"], {"T1": 0})
        self.assertEqual(run.gh.count("pr checks"), 1)

    def test_failed_publication_has_no_pr_and_never_queries_ci(self):
        run = self.ci_run([PASS], publish_fail=True)
        self.assertNotEqual(run.code, 0)
        self.assertEqual((run.result["status"], run.result["etapa"]), ("falha", "publicação"))
        self.assertNotIn("pr", run.result)
        self.assertNotIn("ci", run.result)
        self.assertEqual(run.gh, [])
        self.assertEqual(run.pushed, 0)

    def test_rejected_local_gate_publishes_nothing_and_queries_no_ci(self):
        gate = {"gates": "falha"}
        run = run_driver(self, {"tasks": ["T1"], "attempts": {"T1": [gate, gate]}})
        self.assertNotEqual(run.code, 0)
        self.assertEqual(run.result["status"], "falha")
        self.assertNotEqual(run.result["etapa"], "CI")
        self.assertEqual((run.published, run.gh, run.pushed), ([], [], 0))
        self.assertNotIn("pr", run.result)
        self.assertNotIn("ci", run.result)


if __name__ == "__main__":
    unittest.main()
