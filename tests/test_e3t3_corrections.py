"""E3-T3: no máximo uma correção por task, teto de 2 nas tasks da demanda e 1 própria do CI."""
import unittest

from test_e1t2b_termination import flow
from test_e1t3_failure_classification import FAIL_TESTS, SUCCESS
from test_e3t1_tasks import run_flow
from test_e3t2_review import BLOCKED, INCONCLUSIVE, OK, run_review_flow


def devs(timeline):
    return [e[1] for e in timeline if e[0] == "dev"]


class CorrectUntilReadyTests(unittest.TestCase):
    def test_limit_bounds_corrections_and_reports_used(self):
        for limit, expected in ((0, 0), (1, 1)):
            with self.subTest(limit=limit):
                calls = []
                result = flow.correct_until_ready(
                    lambda previous: calls.append(previous) or {"status": "falha", "motivo": "x"},
                    limit=limit)
                self.assertEqual((len(calls), result["correcoes"]), (1 + expected, expected))

    def test_policy_constants(self):
        self.assertEqual((flow.TASK_CORRECTION_LIMIT, flow.DEMAND_TASK_CORRECTION_LIMIT,
                          flow.CI_CORRECTION_LIMIT), (1, 2, 1))


class PerTaskCorrectionTests(unittest.TestCase):
    def test_initial_approval_spends_nothing(self):
        result, timeline, _, _ = run_flow(self, (SUCCESS,) * 2, ("T1", "T2"))
        self.assertEqual(devs(timeline), ["T1", "T2"])
        self.assertEqual(result["correcoes"], {"T1": 0, "T2": 0})
        self.assertEqual(result["rodadas_correcao"], 0)

    def test_approved_correction_revalidates_and_reviews_again(self):
        result, timeline, _, harness = run_review_flow(self, (SUCCESS, SUCCESS), [BLOCKED, OK])
        self.assertEqual([e[0] for e in timeline], ["dev", "gates", "revisão", "dev", "gates", "revisão", "commit"])
        self.assertEqual(result["correcoes"], {"T1": 1})
        self.assertEqual(len(harness.published()), 1)

    def test_second_rejection_in_same_task_stops_after_one_correction(self):
        for verdicts in ([BLOCKED, BLOCKED], [INCONCLUSIVE, BLOCKED], [BLOCKED, INCONCLUSIVE]):
            with self.subTest(verdicts=[v["parecer"] for v in verdicts]):
                result, timeline, _, harness = run_review_flow(self, (SUCCESS,) * 3, verdicts, ("T1", "T2"))
                self.assertEqual(devs(timeline), ["T1", "T1"])  # uma única chamada corretiva
                self.assertEqual((result["status"], result["etapa"]), ("falha", "revisão"))
                self.assertEqual(result["rodadas_correcao"], 1)
                self.assertEqual(result["correcoes"], {"T1": 1})
                self.assertIn("T1 reprovada após 1 correção", result["motivo"])
                self.assertEqual(result["tasks_concluidas"], [])
                self.assertEqual(harness.published(), [])

    def test_counters_are_independent_per_task(self):
        result, timeline, _, harness = run_flow(
            self, (FAIL_TESTS, SUCCESS, FAIL_TESTS, SUCCESS), ("T1", "T2"), ci=[None])
        self.assertEqual(devs(timeline), ["T1", "T1", "T2", "T2"])
        self.assertEqual(result["correcoes"], {"T1": 1, "T2": 1})
        self.assertEqual((result["status"], result["rodadas_correcao"]), ("sucesso", 2))
        self.assertEqual(len(harness.published()), 1)

    def test_demand_cap_stops_third_task_without_correction(self):
        result, timeline, _, harness = run_flow(
            self, (FAIL_TESTS, SUCCESS, FAIL_TESTS, SUCCESS, FAIL_TESTS, SUCCESS), ("T1", "T2", "T3"))
        self.assertEqual(devs(timeline), ["T1", "T1", "T2", "T2", "T3"])
        self.assertEqual(result["correcoes"], {"T1": 1, "T2": 1, "T3": 0})
        self.assertEqual((result["status"], result["rodadas_correcao"]), ("falha", 2))
        self.assertIn("teto de 2 correções da demanda", result["motivo"])
        self.assertEqual(result["tasks_concluidas"], ["T1", "T2"])
        self.assertEqual(harness.published(), [])

    def test_operational_failure_does_not_spend_correction(self):
        result, timeline, _, _ = run_review_flow(
            self, (SUCCESS,), [flow.infrastructure_failure("OPENCODE_TIMEOUT")], ("T1", "T2"))
        self.assertEqual(devs(timeline), ["T1"])
        self.assertEqual((result["codigo"], result["rodadas_correcao"]), ("OPENCODE_TIMEOUT", 0))
        self.assertEqual(result["tasks_concluidas"], [])


class CICorrectionTests(unittest.TestCase):
    def test_ci_has_own_correction_after_tasks_spent_the_cap(self):
        result, timeline, _, harness = run_flow(
            self, (FAIL_TESTS, SUCCESS, FAIL_TESTS, SUCCESS, SUCCESS), ("T1", "T2"),
            ci=[flow.CICheckFailed("x"), None])
        self.assertEqual(devs(timeline), ["T1", "T1", "T2", "T2", "demanda"])
        self.assertEqual(result["correcoes"], {"T1": 1, "T2": 1, "ci": 1})
        self.assertEqual((result["status"], result["rodadas_correcao"]), ("sucesso", 3))

    def test_second_ci_failure_stops_without_new_correction(self):
        result, timeline, _, _ = run_flow(
            self, (SUCCESS, SUCCESS), ci=[flow.CICheckFailed("x"), flow.CICheckFailed("y")])
        self.assertEqual(devs(timeline), ["T1", "demanda"])
        self.assertEqual((result["status"], result["etapa"]), ("falha", "CI"))
        self.assertEqual(result["correcoes"], {"T1": 0, "ci": 1})
        self.assertIn("limite de 1 correção do CI", result["motivo"])

    def test_failed_ci_correction_stops(self):
        result, timeline, _, _ = run_flow(self, (SUCCESS, FAIL_TESTS), ci=[flow.CICheckFailed("x")])
        self.assertEqual(devs(timeline), ["T1", "demanda"])
        self.assertEqual(result["status"], "falha")
        self.assertEqual(result["correcoes"]["ci"], 1)


if __name__ == "__main__":
    unittest.main()
