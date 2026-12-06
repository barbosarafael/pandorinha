"""E2-T1b: decisão que altera o resultado interrompe sem correção, defeito ou publicação."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_e1t2b_termination import MainHarness, flow
from test_e1t3_failure_classification import FAIL_TESTS, SUCCESS, reporting

DECISION = {"status": "decisão necessária", "etapa": "implementação",
            "pergunta": "Execuções antigas não têm duração. Deixo a coluna vazia?"}


class ReportTests(unittest.TestCase):
    def test_prompt_requires_decision_only_when_result_changes(self):
        prompt = flow.container_prompt("demanda")
        self.assertIn('"decisão necessária"', prompt)
        self.assertIn("pergunta", prompt)
        self.assertIn("resultado, os limites ou os critérios de aceite", prompt)
        self.assertIn("Decisões técnicas", prompt)
        self.assertIn("não exigem consulta", prompt)

    def test_report_with_decision_is_valid_and_ignores_motivo(self):
        report = flow.validate_container_report({**DECISION, "motivo": "livre", "extra": 1})
        self.assertEqual(report, DECISION)

    def test_decision_requires_question_within_limit(self):
        for pergunta in (None, 1, "", "  \n", "\u202e\x00", "x" * 1001):
            with self.subTest(pergunta=pergunta):
                with self.assertRaises(ValueError):
                    flow.validate_container_report({**DECISION, "pergunta": pergunta})
        flow.validate_container_report({**DECISION, "pergunta": "x" * 1000})

    def test_decision_rejects_host_stage(self):
        for etapa in ("execução", "CI", None):
            with self.subTest(etapa=etapa), self.assertRaises(ValueError):
                flow.validate_container_report({**DECISION, "etapa": etapa})

    def test_question_control_and_bidi_chars_removed(self):
        report = flow.validate_container_report(
            {**DECISION, "pergunta": " Coluna\x00 vazia\u202e?\r\nSim\u2066 ou não\x9b? "})
        self.assertEqual(report["pergunta"], "Coluna vazia?\nSim ou não?")
        report = flow.validate_container_report(
            {**DECISION, "pergunta": "a\u200e\u200f\u061c\u2028\u2029\ufeffb"})
        self.assertEqual(report["pergunta"], "ab")

    def test_question_limit_counts_code_points_like_chat(self):
        flow.validate_container_report({**DECISION, "pergunta": "😀" * 1000})
        with self.assertRaises(ValueError):
            flow.validate_container_report({**DECISION, "pergunta": "😀" * 1001})

    def test_question_is_not_kept_in_other_statuses(self):
        self.assertNotIn("pergunta", flow.validate_container_report({**SUCCESS, "pergunta": "x"}))


class DecisionFlowTests(unittest.TestCase):
    def run_main(self, developer, extra=()):
        with tempfile.TemporaryDirectory() as tmp:
            harness = MainHarness(self, Path(tmp))
            harness.developer.side_effect = developer
            with patch.object(flow, "sync_workspace"), \
                    patch.object(flow, "run_staging_git") as git:
                for target in extra:
                    harness.stack.enter_context(target)
                result = harness.main(self)
            self.git = git
            return result, harness

    def assert_decision(self, result, harness, rounds):
        self.assertEqual(result["status"], "decisão necessária")
        self.assertEqual(result["pergunta"], DECISION["pergunta"])
        self.assertEqual(result["rodadas_correcao"], rounds)
        self.assertNotIn("codigo", result)
        self.assertNotIn("motivo", result)
        self.assertEqual(result["branch"], "chat/teste")
        self.assertEqual(harness.published(), [])
        self.assertEqual([c for c in self.git.call_args_list if "commit" in c.args or "push" in c.args], [])

    def test_decision_on_initial_run_stops_without_correction_or_publish(self):
        developer = reporting(DECISION)
        result, harness = self.run_main(developer)
        self.assert_decision(result, harness, rounds=0)
        self.assertEqual(len(developer.calls), 1)
        self.assertEqual(result["falhas"], [])
        self.assertEqual(result["etapa"], "implementação")
        harness.progress.assert_any_call("execução", "concluída", None, task="T1")
        self.assertNotIn("falhou", [c.args[1] for c in harness.progress.call_args_list if len(c.args) > 1])

    def test_decision_skips_host_validations(self):
        result, harness = self.run_main(reporting(DECISION))
        harness.validations.assert_not_called()

    def test_decision_discovered_during_correction_keeps_round_without_extra_round(self):
        developer = reporting(FAIL_TESTS, DECISION, SUCCESS)
        result, harness = self.run_main(developer)
        self.assert_decision(result, harness, rounds=1)
        self.assertEqual(len(developer.calls), 2)
        self.assertEqual([f["motivo"] for f in result["falhas"]], ["teste x falhou"])

    def test_decision_after_ci_failure_does_not_push_and_keeps_pr(self):
        developer = reporting(SUCCESS, DECISION)
        pr = "https://github.com/barbosarafael/pandorinha/pull/80"
        result, harness = self.run_main(developer, extra=(
            patch.object(flow, "wait_checks", side_effect=flow.CICheckFailed("test falhou")),
            # git diff --cached: 1 (há alterações); gh pr view: URL do PR.
            patch.object(flow.subprocess, "run", side_effect=lambda cmd, **k: subprocess.CompletedProcess(
                cmd, 0 if cmd[0] == "gh" else 1, pr + "\n", "")),
        ))
        pushes = [c for c in self.git.call_args_list if c.args and c.args[0] == "push"]
        self.assertEqual(pushes, [])
        self.assertEqual(len(harness.published()), 1)
        self.assertEqual(result["status"], "decisão necessária")
        self.assertEqual(result["pr"], pr)
        self.assertEqual(result["rodadas_correcao"], 1)
        self.assertNotIn("motivo", result)
        self.assertEqual(len(developer.calls), 2)

    def test_decision_report_with_nonzero_exit_stays_run_failure(self):
        result, harness = self.run_main(reporting(DECISION, code=1))
        self.assertEqual(result["status"], "falha")
        self.assertEqual(result["codigo"], "OPENCODE_RUN_FAILED")
        self.assertNotIn("pergunta", result)

    def test_technical_decision_with_success_publishes_without_consultation(self):
        # Lacuna declarada: prova o fluxo do host, não o julgamento do modelo.
        developer = reporting({**SUCCESS, "motivo": "escolhi nomes e estrutura"})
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
        self.assertEqual(len(developer.calls), 1)


if __name__ == "__main__":
    unittest.main()
