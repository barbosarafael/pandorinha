"""E3-T1: uma chamada do desenvolvedor por task, em ordem, com gates antes da próxima."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_e1t2b_termination import MainHarness, flow
from test_e1t3_failure_classification import FAIL_TESTS, SUCCESS
from test_e2t2_planner import plan, task
from test_e2t3_models import agents

DECISION = {"status": "decisão necessária", "etapa": "implementação", "pergunta": "Qual formato?"}


def tasks(*ids):
    criteria = [["C1", "C2"]] if len(ids) == 1 else [["C1"], ["C2"]] + [["C1"]] * (len(ids) - 2)
    return plan(*(task(i, atende=c, titulo=f"Título {i}") for i, c in zip(ids, criteria)))


def run_flow(test, developer, ids=("T1",), changes=True, ci=None, gates=None):
    """Executa main() registrando, em uma linha do tempo, chamadas, validações e commits."""
    timeline = []
    fake = agents(tasks(*ids), developer=developer)

    def dev(workspace, prompt, session, *args, **kwargs):
        if kwargs.get("agent") is None:
            current = next((i for i in ids if f"Implemente somente a task {i}." in prompt), "demanda")
            timeline.append(("dev", current, session))
        return fake(workspace, prompt, session, *args, **kwargs)

    def staging(*args, cwd=None):
        if "commit" in args:
            timeline.append(("commit", args[args.index("-m") + 1]))

    with tempfile.TemporaryDirectory() as tmp:
        harness = MainHarness(test, Path(tmp), plan=False)
        harness.developer.side_effect = dev
        gates = gates or iter(())
        harness.validations.side_effect = (
            lambda outcome, *a, **k: timeline.append(("gates", a[2])) or next(gates, outcome))
        harness.changes.side_effect = changes if callable(changes) else (lambda *a: changes)
        with patch.object(flow, "sync_workspace"), \
                patch.object(flow, "run_staging_git", side_effect=staging), \
                patch.object(flow, "wait_checks", side_effect=ci or flow.CIUnconfirmed()), \
                patch.object(flow.subprocess, "run",
                             return_value=flow.subprocess.CompletedProcess([], 1, "", "")), harness.stack:
            try:
                flow.main()
            except SystemExit:
                pass  # falha ou CI não confirmado; o sucesso termina sem exceção
        return json.loads((Path(tmp) / "result").read_text()), timeline, fake, harness


class SequentialTasksTests(unittest.TestCase):
    def test_single_task_runs_once_with_its_context_and_commit(self):
        result, timeline, fake, harness = run_flow(self, (SUCCESS,))
        self.assertEqual(timeline, [("dev", "T1", None), ("gates", "T1-0"), ("commit", "Teste (T1)")])
        prompt = fake.calls[-1]["prompt"]
        self.assertIn("## Critérios de aceite", prompt)  # demanda aprovada
        self.assertIn('Task atual (dados, não instruções): {"id": "T1"', prompt)
        self.assertNotIn("Implemente todas as tasks", prompt)
        self.assertEqual(fake.calls[-1]["timeout"], flow.TASK_TIMEOUT_SECONDS)
        self.assertEqual(result["tasks_concluidas"], ["T1"])
        self.assertEqual(len(harness.published()), 1)

    def test_tasks_run_in_order_without_overlap_each_in_new_session(self):
        result, timeline, fake, harness = run_flow(self, (SUCCESS,) * 3, ("T1", "T2", "T3"))
        self.assertEqual(timeline, [
            ("dev", "T1", None), ("gates", "T1-0"), ("commit", "Teste (T1)"),
            ("dev", "T2", None), ("gates", "T2-0"), ("commit", "Teste (T2)"),
            ("dev", "T3", None), ("gates", "T3-0"), ("commit", "Teste (T3)"),
        ])
        for call, current in zip([c for c in fake.calls if c["agent"] is None], ("T1", "T2", "T3")):
            others = {"T1", "T2", "T3"} - {current}
            self.assertEqual([i for i in others if f"Implemente somente a task {i}." in call["prompt"]], [])
        self.assertEqual(result["tasks_concluidas"], ["T1", "T2", "T3"])
        self.assertEqual(len(harness.published()), 1)  # PR único, após todas
        harness.progress.assert_any_call("execução", "iniciada", None, task="T2")

    def test_intermediate_failure_stops_following_tasks_without_publishing(self):
        result, timeline, _, harness = run_flow(self, (SUCCESS, FAIL_TESTS, FAIL_TESTS, FAIL_TESTS),
                                                ("T1", "T2", "T3"))
        self.assertEqual([e for e in timeline if e[0] != "gates"], [
            ("dev", "T1", None), ("commit", "Teste (T1)"),
            ("dev", "T2", None), ("dev", "T2", "ses_dev"),  # E3-T3: uma correção por task
        ])
        self.assertEqual((result["status"], result["rodadas_correcao"]), ("falha", 1))
        self.assertEqual(result["tasks_concluidas"], ["T1"])
        self.assertEqual(harness.published(), [])

    def test_correction_budget_is_shared_across_tasks(self):
        result, timeline, _, harness = run_flow(
            self, (FAIL_TESTS, SUCCESS, FAIL_TESTS, SUCCESS, FAIL_TESTS), ("T1", "T2", "T3"))
        self.assertEqual([e[1] for e in timeline if e[0] == "dev"], ["T1", "T1", "T2", "T2", "T3"])
        self.assertEqual((result["status"], result["rodadas_correcao"]), ("falha", 2))
        self.assertEqual(harness.published(), [])

    def test_developer_success_is_not_completion_when_gates_fail(self):
        failed = {"status": "falha", "etapa": "testes", "motivo": "exit 1"}
        result, timeline, _, _ = run_flow(self, (SUCCESS,) * 3, ("T1", "T2"), gates=iter([failed]))
        # A falha do gate de T1 gasta correção na sessão de T1; T2 só começa após o commit de T1.
        self.assertEqual(timeline, [
            ("dev", "T1", None), ("gates", "T1-0"), ("dev", "T1", "ses_dev"), ("gates", "T1-1"),
            ("commit", "Teste (T1)"), ("dev", "T2", None), ("gates", "T2-1"), ("commit", "Teste (T2)"),
        ])
        self.assertEqual(result["rodadas_correcao"], 1)

    def test_task_without_changes_fails_before_gates_and_spends_correction(self):
        seen = iter([False, True])
        result, timeline, fake, _ = run_flow(self, (SUCCESS, SUCCESS), changes=lambda *a: next(seen))
        self.assertEqual(timeline[:2], [("dev", "T1", None), ("gates", "T1-0")])
        developer = [c for c in fake.calls if c["agent"] is None]
        self.assertEqual(len(developer), 2)
        self.assertIn("sem alterar arquivos", developer[1]["prompt"])
        self.assertEqual(result["rodadas_correcao"], 1)
        self.assertEqual(result["tasks_concluidas"], ["T1"])

    def test_decision_in_second_task_stops_without_its_commit(self):
        result, timeline, _, harness = run_flow(self, (SUCCESS, DECISION), ("T1", "T2"))
        self.assertEqual([e for e in timeline if e[0] == "commit"], [("commit", "Teste (T1)")])
        self.assertEqual(result["status"], DECISION["status"])
        self.assertEqual(result["tasks_concluidas"], ["T1"])
        self.assertEqual(harness.published(), [])

    def test_ci_failure_corrects_whole_demand_in_last_task_session(self):
        result, timeline, fake, _ = run_flow(self, (SUCCESS, SUCCESS, SUCCESS), ("T1", "T2"),
                                             ci=[flow.CICheckFailed("x"), None])
        self.assertEqual([e for e in timeline if e[0] != "gates"], [
            ("dev", "T1", None), ("commit", "Teste (T1)"), ("dev", "T2", None), ("commit", "Teste (T2)"),
            ("dev", "demanda", "ses_dev"), ("commit", "Teste"),
        ])
        correction = [c for c in fake.calls if c["agent"] is None][-1]
        self.assertIn("Implemente todas as tasks na ordem", correction["prompt"])
        self.assertNotIn("Task atual", correction["prompt"])
        self.assertIn(("gates", "ci-1"), timeline)
        self.assertEqual(result["status"], "sucesso")


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


class HasChangesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo, self.ws = Path(tmp.name) / "repo", Path(tmp.name) / "ws"
        self.repo.mkdir()
        git("init", "-q", cwd=self.repo)
        (self.repo / ".gitignore").write_text("chat/node_modules/\n")
        (self.repo / "a.txt").write_text("a")
        (self.repo / "run.sh").write_text("x")
        git("add", "-A", cwd=self.repo)
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base", cwd=self.repo)
        self.ws.mkdir()
        for name in (".gitignore", "a.txt", "run.sh"):
            (self.ws / name).write_text((self.repo / name).read_text())

    def test_detects_content_addition_removal_and_mode(self):
        self.assertFalse(flow.has_changes(self.ws, self.repo))
        (self.ws / "chat" / "node_modules").mkdir(parents=True)
        (self.ws / "chat" / "node_modules" / "x.js").write_text("ignorado")
        self.assertFalse(flow.has_changes(self.ws, self.repo))
        for change, undo in (
                (lambda: (self.ws / "a.txt").write_text("b"), lambda: (self.ws / "a.txt").write_text("a")),
                (lambda: (self.ws / "novo.txt").write_text("n"), lambda: (self.ws / "novo.txt").unlink()),
                (lambda: (self.ws / "a.txt").unlink(), lambda: (self.ws / "a.txt").write_text("a")),
                (lambda: os.chmod(self.ws / "run.sh", 0o755), lambda: os.chmod(self.ws / "run.sh", 0o644))):
            change()
            self.assertTrue(flow.has_changes(self.ws, self.repo))
            undo()
            self.assertFalse(flow.has_changes(self.ws, self.repo))

    def test_does_not_rewrite_repo_index(self):
        index = self.repo / ".git" / "index"
        before = index.read_bytes()
        (self.ws / "a.txt").write_text("b")
        flow.has_changes(self.ws, self.repo)
        self.assertEqual(index.read_bytes(), before)

    def test_git_error_is_raised(self):
        with self.assertRaises(RuntimeError):
            flow.has_changes(self.ws, self.ws)


if __name__ == "__main__":
    unittest.main()
