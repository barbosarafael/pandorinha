"""E3-T3 (validação real): o diff do host é o inventário completo; o contador por task
registra a correção gasta mesmo quando a task para por decisão ou falha operacional."""
import unittest

from test_e1t2b_termination import flow
from test_e1t3_failure_classification import SUCCESS
from test_e3t1_tasks import DECISION
from test_e3t2_review import INCONCLUSIVE, run_review_flow


class ScopeInventoryPromptTests(unittest.TestCase):
    def test_review_prompt_declares_diff_as_complete_host_inventory(self):
        prompt = flow.code_review_prompt("d", [], {"id": "T1"}, "", False, "parecer-T1-0.json")
        self.assertIn("inventário completo", prompt)
        self.assertIn("arquivos novos", prompt)
        self.assertIn("não foram alterados", prompt)
        self.assertIn("não exija Git", prompt)

    def test_truncated_diff_is_never_presented_as_complete_inventory(self):
        prompt = flow.code_review_prompt("d", [], {"id": "T1"}, "", True, "parecer-T1-0.json")
        self.assertIn("está incompleto: não prova o escopo de arquivos", prompt)
        self.assertNotIn("inventário completo", prompt)
        self.assertNotIn("não foram alterados", prompt)
        big = "diff --git a/x b/x\n" + "+" * (flow.REVIEW_DIFF_LIMIT + 10)
        bounded = flow.bounded_review_prompt("d", [], {"id": "T1"}, big.encode(), "parecer-T1-0.json")
        self.assertNotIn("inventário completo", bounded)

    def test_developer_prompt_leaves_file_scope_check_to_host(self):
        for previous in (None, {"status": "falha", "etapa": "revisão", "motivo": "x"}):
            prompt = flow.container_prompt("d", previous, [{"id": "T1"}], None, {"id": "T1"})
            self.assertIn("o revisor independente do host avalia o escopo", prompt)
            self.assertIn("não peça decisão", prompt)


class StoppedTaskCounterTests(unittest.TestCase):
    def test_decision_during_correction_records_spent_correction(self):
        result, *_ = run_review_flow(self, (SUCCESS, DECISION), [INCONCLUSIVE])
        self.assertEqual(result["status"], DECISION["status"])
        self.assertEqual((result["rodadas_correcao"], result["correcoes"]), (1, {"T1": 1}))

    def test_operational_failure_during_correction_records_spent_correction(self):
        result, *_ = run_review_flow(self, (SUCCESS, SUCCESS),
                                     [INCONCLUSIVE, flow.infrastructure_failure("OPENCODE_TIMEOUT")])
        self.assertEqual(result["codigo"], "OPENCODE_TIMEOUT")
        self.assertEqual(result["correcoes"], {"T1": 1})

    def test_stop_without_correction_records_zero(self):
        result, *_ = run_review_flow(self, (DECISION,), [])
        self.assertEqual(result["correcoes"], {"T1": 0})


if __name__ == "__main__":
    unittest.main()
