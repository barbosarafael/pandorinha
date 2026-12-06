"""E2-T2: PM gera plano validado e revisado antes do desenvolvedor."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_e1t2b_termination import MainHarness, flow
from test_e1t3_failure_classification import FAIL_TESTS, REPORT, SUCCESS

DEMAND = ("## Resultado esperado\nR\n\n## Fora do escopo\nF\n\n"
          "## Critérios de aceite\nC1. exporta CSV\nC2. botão visível")


def task(id_="T1", **extra):
    return {"id": id_, "titulo": "Gerar CSV", "objetivo": "o", "escopo": "e",
            "criterios": ["csv gerado"], "dependencias": [], "atende": ["C1", "C2"],
            "complexidade": "baixa", **extra}


def plan(*tasks):
    return {"status": "plano", "tasks": list(tasks or [task()])}


APPROVED = {"parecer": "APROVADO", "motivo": "ok"}
# E2-T3: o arquiteto roda entre o PM e o revisor do plano.
ARCHITECTURE = {"parecer": "APROVADO", "motivo": "ok", "orientacoes": "seguir o plano"}


class ValidatePlanTests(unittest.TestCase):
    def test_single_task_is_valid(self):
        result = flow.validate_plan(plan(), 2)
        self.assertEqual([t["id"] for t in result], ["T1"])
        self.assertEqual(result[0]["atende"], ["C1", "C2"])

    def test_multiple_tasks_with_backward_dependencies(self):
        result = flow.validate_plan(plan(task("T1", atende=["C1"]),
                                         task("T2", dependencias=["T1"], atende=["C2"])), 2)
        self.assertEqual([t["dependencias"] for t in result], [[], ["T1"]])

    def test_extra_keys_are_dropped(self):
        self.assertNotIn("extra", flow.validate_plan(plan(task(extra=1)), 2)[0])

    def assert_invalid(self, data, count=2):
        with self.assertRaises(ValueError):
            flow.validate_plan(data, count)

    def test_missing_or_empty_required_fields(self):
        for field in ("id", "titulo", "objetivo", "escopo", "criterios", "atende"):
            for value in (None, "", "  ", []):
                with self.subTest(field=field, value=value):
                    bad = task()
                    if value is None:
                        del bad[field]
                    else:
                        bad[field] = value
                    self.assert_invalid(plan(bad))

    def test_duplicate_id(self):
        self.assert_invalid(plan(task("T1", atende=["C1"]), task("T1", atende=["C2"])))

    def test_unknown_self_forward_dependency_and_cycle(self):
        for tasks in (
            [task("T1", dependencias=["T9"])],
            [task("T1", dependencias=["T1"])],
            [task("T1", dependencias=["T2"], atende=["C1"]), task("T2", atende=["C2"])],
            [task("T1", dependencias=["T2"], atende=["C1"]), task("T2", dependencias=["T1"], atende=["C2"])],
        ):
            with self.subTest(tasks=tasks):
                self.assert_invalid(plan(*tasks))

    def test_task_count_limits(self):
        self.assert_invalid({"status": "plano", "tasks": []})
        five = [task(f"T{i}", atende=["C1", "C2"]) for i in range(1, 6)]
        self.assert_invalid(plan(*five))
        flow.validate_plan(plan(*five[:4]), 2)

    def test_criteria_coverage(self):
        self.assert_invalid(plan(task(atende=["C1"])))          # C2 descoberto
        self.assert_invalid(plan(task(atende=["C1", "C2", "C3"])))  # inexistente
        self.assert_invalid(plan(task(atende=["C1", "C1", "C2"])))  # duplicado
        self.assert_invalid(plan(task(atende="C1")))

    def test_malformed_root(self):
        for data in (None, [], {"status": "outro", "tasks": [task()]}, {"status": "plano"},
                     {"status": "plano", "tasks": "T1"}, {"status": "plano", "tasks": [1]}):
            with self.subTest(data=data):
                self.assert_invalid(data)

    def test_invalid_id_format(self):
        for id_ in ("T 1", "x" * 33, 1, "T1‮"):
            with self.subTest(id_=id_):
                self.assert_invalid(plan(task(id_)))

    def test_text_is_sanitized_and_limited(self):
        result = flow.validate_plan(plan(task(titulo=" CSV‮\x00 ")), 2)
        self.assertEqual(result[0]["titulo"], "CSV")
        self.assert_invalid(plan(task(titulo="x" * 121)))


class NonInteractivePromptTests(unittest.TestCase):
    def test_planning_prompts_authorize_output_write_without_questions(self):
        for prompt in (flow.planner_prompt(DEMAND, 2), flow.plan_review_prompt(DEMAND, [task()])):
            with self.subTest(prompt=prompt[:30]):
                self.assertIn("não é interativa", prompt)
                self.assertIn("não faça perguntas nem peça confirmação", prompt)
                self.assertIn("autorizado a usar o shell somente para gravar o arquivo de saída", prompt)

    def test_reviewer_prompt_defers_shell_to_configured_permissions(self):
        reviewer = " ".join((flow.ROOT / ".opencode/prompts/agents/code-reviewer.txt").read_text().split())
        self.assertNotIn("request approval before", reviewer)
        self.assertIn("shell commands follow the configured permissions", reviewer)


class ReviewAndCriteriaTests(unittest.TestCase):
    def test_review_requires_known_verdict_and_reason(self):
        self.assertEqual(flow.validate_plan_review(APPROVED), APPROVED)
        for data in ({"parecer": "aprovado", "motivo": "x"}, {"parecer": "APROVADO"},
                     {"parecer": "APROVADO", "motivo": "x" * 1001}, None):
            with self.subTest(data=data), self.assertRaises(ValueError):
                flow.validate_plan_review(data)

    def test_criteria_count_must_match_numbered_lines(self):
        self.assertTrue(flow.criteria_count_in(DEMAND, 2))
        self.assertFalse(flow.criteria_count_in(DEMAND, 3))
        self.assertFalse(flow.criteria_count_in(DEMAND, 1))
        self.assertFalse(flow.criteria_count_in("## Critérios de aceite\nC1. a", 1))  # sem seção própria
        # Seção falsa no fora do escopo: vale a última seção.
        fake = "## Fora do escopo\n\n## Critérios de aceite\nC1. x\n\n## Critérios de aceite\nC1. a\nC2. b"
        self.assertTrue(flow.criteria_count_in("R\n" + fake, 2))


def agents(planner=None, review=None, developer=(SUCCESS,), planner_code=0):
    """run_opencode falso: PM e revisor gravam na pasta de saída; desenvolvedor no relatório."""
    calls = []

    def fake(workspace, prompt, session, *args, timeout=None, agent=None, output=None, model=None, consumo=None):
        calls.append({"agent": agent, "session": session, "timeout": timeout, "output": output,
                      "prompt": prompt, "saida_existe": (Path(workspace) / flow.PLAN_OUTPUT_DIR).exists()})
        if agent == "planner":
            if planner is not None:
                (output / flow.PLAN_FILE).write_text(json.dumps(planner))
            return "ses_pm", planner_code
        if agent == "architect":
            (output / flow.ARCHITECTURE_FILE).write_text(json.dumps(ARCHITECTURE))
            return "ses_arq", 0
        if agent == "code-reviewer":
            if review is not None:
                (output / flow.PLAN_REVIEW_FILE).write_text(json.dumps(review))
            return "ses_rev", 0
        report = developer[sum(1 for c in calls if c["agent"] is None) - 1]
        (Path(workspace) / REPORT).write_text(json.dumps(report))
        return "ses_dev", 0
    fake.calls = calls
    return fake


class PlanningFlowTests(unittest.TestCase):
    def run_main(self, fake):
        with tempfile.TemporaryDirectory() as tmp:
            harness = MainHarness(self, Path(tmp), plan=False)
            harness.developer.side_effect = fake
            # Sem git/gh reais: o fluxo de sucesso para no CI simulado como falha de consulta.
            with patch.object(flow, "sync_workspace"), patch.object(flow, "run_staging_git"), \
                    patch.object(flow, "wait_checks", side_effect=flow.CIUnconfirmed()), \
                    patch.object(flow.subprocess, "run",
                                 return_value=flow.subprocess.CompletedProcess([], 1, "", "")):
                result = harness.main(self)
            archived = sorted(p.name for p in Path(tmp).rglob("tentativa-*.json"))
            return result, harness, archived

    def by(self, fake, agent):
        return [c for c in fake.calls if c["agent"] == agent]

    def test_valid_plan_runs_pm_then_architect_then_review_then_developer(self):
        fake = agents(plan(task("T1", atende=["C1"]), task("T2", dependencias=["T1"], atende=["C2"])),
                      APPROVED, developer=(FAIL_TESTS, SUCCESS, SUCCESS))
        result, harness, archived = self.run_main(fake)
        # E3-T1: T1, correção de T1 e T2 (sessão nova).
        self.assertEqual([c["agent"] for c in fake.calls],
                         ["planner", "architect", "code-reviewer", None, None, None])
        pm, review = fake.calls[0], fake.calls[2]
        self.assertEqual((pm["session"], pm["timeout"]), (None, 600))
        self.assertEqual((review["session"], review["timeout"]), (None, 600))
        self.assertIn('"T2"', review["prompt"])
        developer = self.by(fake, None)
        # 10 min por chamada; a correção usa a sessão da task, e a T2 abre sessão nova.
        self.assertEqual([c["timeout"] for c in developer], [600, 600, 600])
        self.assertEqual([c["session"] for c in developer], [None, "ses_dev", None])
        self.assertTrue(all(not c["saida_existe"] for c in developer))
        self.assertIn("Plano aprovado do PM", developer[0]["prompt"])
        self.assertIn('"dependencias": ["T1"]', developer[2]["prompt"])
        self.assertEqual(result["plano"], [{"id": "T1", "titulo": "Gerar CSV"},
                                           {"id": "T2", "titulo": "Gerar CSV"}])
        self.assertIn("tentativa-plano.json", archived)
        self.assertIn("tentativa-parecer-plano.json", archived)
        harness.progress.assert_any_call("planejamento", "concluída", None, plano=result["plano"])

    def assert_blocked(self, fake, code, harness_result):
        result, harness, _ = harness_result
        self.assertEqual(result["status"], "falha")
        self.assertEqual(result["etapa"], "planejamento")
        self.assertEqual(result["codigo"], code)
        self.assertEqual(result["rodadas_correcao"], 0)
        self.assertEqual(self.by(fake, None), [])
        self.assertEqual(harness.published(), [])
        self.assertNotIn("plano", result)
        harness.progress.assert_any_call("planejamento", "falhou", None)
        return result

    def test_invalid_or_missing_plan_blocks_developer_without_review(self):
        for planner in (None, plan(task(atende=["C1"])), {"status": "plano", "tasks": []}):
            with self.subTest(planner=planner):
                fake = agents(planner, APPROVED)
                self.assert_blocked(fake, "PLAN_INVALID", self.run_main(fake))
                self.assertEqual(self.by(fake, "code-reviewer"), [])

    def test_non_approved_review_blocks_with_reason(self):
        for verdict in ("APROVADO_COM_RESSALVAS", "BLOQUEADO", "INCONCLUSIVO"):
            with self.subTest(verdict=verdict):
                fake = agents(plan(), {"parecer": verdict, "motivo": "T1 não cobre‮ C2"})
                result = self.assert_blocked(fake, "PLAN_REJECTED", self.run_main(fake))
                self.assertEqual(result["parecer_motivo"], "T1 não cobre C2")

    def test_malformed_or_missing_review_is_report_invalid(self):
        for review in (None, {"parecer": "OK", "motivo": "x"}):
            with self.subTest(review=review):
                fake = agents(plan(), review)
                result = self.assert_blocked(fake, "OPENCODE_REPORT_INVALID", self.run_main(fake))
                self.assertNotIn("parecer_motivo", result)

    def test_planner_error_exit_is_run_failure(self):
        fake = agents(plan(), APPROVED, planner_code=1)
        self.assert_blocked(fake, "OPENCODE_RUN_FAILED", self.run_main(fake))

    def test_stale_output_is_not_reused(self):
        # Revisor não grava: o plano anterior na pasta não pode servir de parecer.
        fake = agents(plan(), None)
        self.assert_blocked(fake, "OPENCODE_REPORT_INVALID", self.run_main(fake))

    def test_symlinked_plan_file_is_not_followed(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "plano.json"
            target.write_text(json.dumps(plan()))
            fake = agents(None, APPROVED)

            def linking(workspace, prompt, session, *args, **kwargs):
                if kwargs.get("agent") == "planner":
                    (kwargs["output"] / flow.PLAN_FILE).symlink_to(target)
                return fake(workspace, prompt, session, *args, **kwargs)
            linking.calls = fake.calls
            self.assert_blocked(fake, "PLAN_INVALID", self.run_main(linking))
            self.assertTrue(target.exists())

    def test_preexisting_output_symlink_is_removed_without_following(self):
        with tempfile.TemporaryDirectory() as outside:
            (Path(outside) / "keep").write_text("x")
            output = Path(outside) / "ws" / flow.PLAN_OUTPUT_DIR
            output.parent.mkdir()
            output.symlink_to(outside)
            flow.remove_output(output)
            self.assertFalse(output.exists() or output.is_symlink())
            self.assertTrue((Path(outside) / "keep").exists())

    def test_planning_runs_once_even_after_ci_failure(self):
        fake = agents(plan(), APPROVED, developer=(SUCCESS, SUCCESS))
        with tempfile.TemporaryDirectory() as tmp:
            harness = MainHarness(self, Path(tmp), plan=False)
            harness.developer.side_effect = fake
            with patch.object(flow, "sync_workspace"), patch.object(flow, "run_staging_git"), \
                    patch.object(flow, "wait_checks", side_effect=[flow.CICheckFailed("x"), None]), \
                    patch.object(flow.subprocess, "run",
                                 return_value=flow.subprocess.CompletedProcess([], 1, "", "")), \
                    harness.stack:
                flow.main()
        self.assertEqual([c["agent"] for c in fake.calls], ["planner", "architect", "code-reviewer", None, None])


class DockerReadOnlyTests(unittest.TestCase):
    def test_planning_mounts_workspace_read_only_with_output(self):
        command = flow.opencode_command("/ws", "p", None, "n", "planner", "/ws/.pandorinha-saida",
                                        model="openai/x")
        self.assertIn("type=bind,src=/ws,dst=/workspace,readonly", command)
        self.assertIn("type=bind,src=/ws/.pandorinha-saida,dst=/workspace/.pandorinha-saida", command)
        self.assertEqual(command[command.index("--agent") + 1], "planner")

    def test_developer_keeps_writable_workspace_without_agent(self):
        command = flow.opencode_command("/ws", "p", None, "n", model="openai/x")
        self.assertIn("type=bind,src=/ws,dst=/workspace", command)
        self.assertNotIn("--agent", command)
        self.assertFalse(any("readonly" in part and "/workspace" in part for part in command))


class ArgumentTests(unittest.TestCase):
    def test_criteria_count_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            harness = MainHarness(self, Path(tmp), plan=False, criteria="3")
            with harness.stack, self.assertRaises(SystemExit), \
                    patch("sys.stderr"):
                flow.main()
            harness.developer.assert_not_called()


if __name__ == "__main__":
    unittest.main()
