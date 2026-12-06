"""E3-T4: eventos de plano, revisão e causa de falha para a lista de tasks do Chat."""
import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from test_e1t3_failure_classification import SUCCESS
from test_e3t2_review import BLOCKED, OK, flow, run_review_flow

EXEC_FAILED = {"status": "falha", "etapa": "execução", "motivo": "OpenCode não executou"}


def events(harness):
    out = []
    for call in harness.progress.call_args_list:
        stage, state = call.args[0], call.args[1] if len(call.args) > 1 else "iniciada"
        out.append((stage, state, call.kwargs.get("task"), call.kwargs.get("causa")))
    return out


def task_events(harness):
    return [e for e in events(harness) if e[0] in ("execução", "correção", "revisão")]


class TaskEventTests(unittest.TestCase):
    def test_plan_is_emitted_with_id_and_title_only(self):
        result, _, _, harness = run_review_flow(self, (SUCCESS,), [OK])
        call = next(c for c in harness.progress.call_args_list if c.args[:2] == ("planejamento", "concluída"))
        self.assertEqual(call.kwargs["plano"], [{"id": "T1", "titulo": "Título T1"}])
        self.assertEqual(call.kwargs["plano"], result["plano"])

    def test_approved_review_precedes_task_completion(self):
        _, _, _, harness = run_review_flow(self, (SUCCESS,), [OK])
        self.assertEqual(task_events(harness), [
            ("execução", "iniciada", "T1", None), ("revisão", "iniciada", "T1", None),
            ("revisão", "concluída", "T1", None), ("execução", "concluída", "T1", None)])

    def test_blocked_review_concludes_review_and_fails_task_as_rejection(self):
        _, _, _, harness = run_review_flow(self, (SUCCESS, SUCCESS), [BLOCKED, OK])
        self.assertEqual(task_events(harness), [
            ("execução", "iniciada", "T1", None), ("revisão", "iniciada", "T1", None),
            ("revisão", "concluída", "T1", None), ("execução", "falhou", "T1", "reprovação"),
            ("correção", "iniciada", "T1", None), ("revisão", "iniciada", "T1", None),
            ("revisão", "concluída", "T1", None), ("correção", "concluída", "T1", None)])

    def test_review_exception_is_operational_and_not_rejection(self):
        _, _, _, harness = run_review_flow(self, (SUCCESS,), [flow.infrastructure_failure("OPENCODE_TIMEOUT")])
        self.assertEqual(task_events(harness), [
            ("execução", "iniciada", "T1", None), ("revisão", "iniciada", "T1", None),
            ("revisão", "falhou", "T1", None), ("execução", "falhou", "T1", "operacional")])

    def test_failure_with_code_is_operational(self):
        _, _, _, harness = run_review_flow(self, (EXEC_FAILED,), [])
        self.assertEqual(task_events(harness)[-1], ("execução", "falhou", "T1", "operacional"))
        self.assertNotIn("revisão", [e[0] for e in events(harness)])

    def test_causa_is_not_attached_to_other_stages(self):
        _, _, _, harness = run_review_flow(self, (EXEC_FAILED,), [])
        for stage, state, _, causa in events(harness):
            if stage not in ("execução", "correção"):
                self.assertIsNone(causa, stage)


class ProgressOutputTests(unittest.TestCase):
    def emit(self, *args, **kwargs):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            flow.progress(*args, **kwargs)
        return buffer.getvalue()

    def test_silent_without_chat_events(self):
        with patch.dict(os.environ, {"PANDORINHA_CHAT_EVENTS": "0"}):
            self.assertEqual(self.emit("planejamento", "concluída", plano=[]), "")

    def test_worst_case_plan_line_fits_chat_limit(self):
        plano = [{"id": f"T{i}", "titulo": "ação 😀" * 20} for i in range(1, 5)]  # 4 × 120 caracteres
        with patch.dict(os.environ, {"PANDORINHA_CHAT_EVENTS": "1"}):
            line = self.emit("planejamento", "concluída", plano=plano).rstrip("\n")
        self.assertLessEqual(len(line), 4096)
        self.assertEqual(json.loads(line.removeprefix("PANDORINHA_EVENT "))["plano"], plano)


if __name__ == "__main__":
    unittest.main()
