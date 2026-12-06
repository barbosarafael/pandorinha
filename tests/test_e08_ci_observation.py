import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_e1t2b_termination import APPROVED_REVIEW, DEMAND, PLAN, PLANNED


spec = importlib.util.spec_from_file_location(
    "ci_flow", Path(__file__).resolve().parents[1] / "scripts/run_e08.py"
)
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


class CIObservationTests(unittest.TestCase):
    def run_flow(self, checks):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            demand, result = root / "demand", root / "result"
            demand.write_text(DEMAND)
            executions, publications = [], []
            checks = iter(checks)

            def fake_run(*args, cwd=None):
                if args[:2] == ("git", "clone"):
                    Path(args[-1]).mkdir()
                elif args[0] == "docker":
                    workspace = Path(next(arg.split("src=", 1)[1].split(",dst=", 1)[0]
                                          for arg in args if arg.startswith("type=bind,src=")))
                    executions.append(1)
                    (workspace / ".pandorinha-resultado.json").write_text(json.dumps(
                        {"status": "sucesso", "etapa": "testes", "motivo": "ok"}))
                elif args[0] == "sh":
                    publications.append(1)

            def subprocess_run(args, **kwargs):
                if args[:3] == ["gh", "pr", "checks"]:
                    value = next(checks)
                    if isinstance(value, Exception):
                        raise value
                    return value
                if args[:3] == ["gh", "pr", "view"]:
                    return subprocess.CompletedProcess(args, 0, "https://github.com/barbosarafael/pandorinha/pull/123\n", "")
                if args[:3] == ["git", "diff", "--cached"]:
                    return subprocess.CompletedProcess(args, 1, "", "")
                self.fail(f"unexpected subprocess: {args}")

            argv = ["run_e08.py", "--branch", "chat/teste", "--title", "Teste",
                    "--criteria-count", "2", "--demand", str(demand), "--result", str(result)]
            def fake_opencode(workspace, prompt, session, execution_id, round_number, observation_context, **kwargs):
                self.assertEqual(session, "ses_test" if executions else None)
                fake_run(*flow.opencode_command(workspace, prompt, session, model=kwargs["model"]))
                return "ses_test", 0

            with patch.object(flow.Path, "home", return_value=root), \
                 patch.object(flow, "prepare_base"), patch.object(flow, "check_infrastructure"), patch.object(flow, "install_base"), \
                 patch.object(flow, "plan_demand", return_value=PLANNED), \
                 patch.object(flow, "run", side_effect=fake_run), \
                 patch.object(flow, "run_opencode", side_effect=fake_opencode), \
                 patch.object(flow, "run_staging_git") as staging, \
                 patch.object(flow, "sync_workspace"), patch.object(flow, "has_changes", return_value=True), \
                 patch.object(flow, "apply_validations", side_effect=lambda outcome, *args: outcome), \
                patch.object(flow, "review_task", return_value=APPROVED_REVIEW), \
                 patch.object(flow.subprocess, "run", side_effect=subprocess_run), \
                 patch.object(flow.time, "sleep"), patch.object(sys, "argv", argv):
                try:
                    flow.main()
                except SystemExit:
                    pass
                return json.loads(result.read_text()), len(executions), len(publications), staging.call_args_list

    def test_unconfirmed_ci_never_starts_corrections_or_loses_published_pr(self):
        scenarios = {
            "other_pending": [subprocess.CompletedProcess([], 1, "GitGuardian\tpending\t0\turl\n", "")] * 60,
            "pending": [subprocess.CompletedProcess([], 1, "test\tpending\t0\turl\n", "")] * 60,
            "missing": [subprocess.CompletedProcess([], 1, "", "no checks reported")] * 60,
            "required_absent": [subprocess.CompletedProcess([], 0, "GitGuardian Security Checks\tpass\t1s\turl\n", "")] * 60,
            "required_absent_other_failure": [subprocess.CompletedProcess([], 1, "GitGuardian\tfail\t1s\turl\n", "")] * 60,
            "required_skipped": [subprocess.CompletedProcess([], 0, "test\tskipping\t0\turl\nGitGuardian\tpass\t1s\turl\n", "")] * 60,
            "query_error": [subprocess.CompletedProcess([], 1, "", "API unavailable")],
            "missing_cli": [FileNotFoundError("gh")],
            "query_timeout": [subprocess.TimeoutExpired("gh", 300)],
            "ambiguous_success": [subprocess.CompletedProcess([], 0, "unexpected response", "")],
            "error_with_failure_text": [subprocess.CompletedProcess([], 1, "", "failed to query GitHub")],
            "partial_response_with_error": [subprocess.CompletedProcess([], 1, "test\tfail\t10s\turl\n", "API error")],
            "unrecognized_status": [subprocess.CompletedProcess([], 0, "test\tcancelled\t10s\turl\n", "")],
            "only_skipped": [subprocess.CompletedProcess([], 0, "test\tskipping\t0\turl\n", "")] * 60,
            "inconsistent_exit": [subprocess.CompletedProcess([], 0, "test\tfail\t10s\turl\n", "")],
        }
        for name, checks in scenarios.items():
            with self.subTest(name=name):
                result, executions, publications, staging = self.run_flow(checks)
                self.assertEqual(result["status"], "falha")
                self.assertEqual(result["etapa"], "CI")
                self.assertIn("CI não confirmado", result["motivo"])
                self.assertEqual(result["ci"], "pendente" if name in ("pending", "missing_pending") else "nao_confirmado")
                self.assertEqual(result["rodadas_correcao"], 0)
                self.assertEqual(executions, 1)
                self.assertEqual(publications, 1)
                self.assertEqual(result["pr"], "https://github.com/barbosarafael/pandorinha/pull/123")
                self.assertFalse(any(call.args[0] == "push" for call in staging))

    def test_confirmed_success_requires_pass_and_all_other_checks_complete(self):
        passed = subprocess.CompletedProcess([], 0, "test\tpass\t10s\turl\nlint\tskipping\t0\turl\n", "")
        result, executions, _, _ = self.run_flow([passed])
        self.assertEqual(result["status"], "sucesso")
        self.assertEqual(result["ci"], "aprovado")
        self.assertEqual(result["rodadas_correcao"], 0)
        self.assertEqual(executions, 1)

    def test_required_check_is_the_job_declared_in_the_ci_workflow(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/ci.yml").read_text()
        jobs = re.search(r"^jobs:\n((?:  [\w-]+:\n(?:    .*\n|\n)*)+)", workflow, re.M).group(1)
        self.assertIn(flow.REQUIRED_CHECK, re.findall(r"^  ([\w-]+):", jobs, re.M))

    def test_waits_until_required_test_check_is_approved(self):
        checks = [
            subprocess.CompletedProcess([], 0, "GitGuardian\tpass\t1s\turl\n", ""),
            subprocess.CompletedProcess([], 0, "GitGuardian\tpass\t1s\turl\ntest\tpass\t10s\turl\n", ""),
        ]
        with patch.object(flow.subprocess, "run", side_effect=checks) as run, \
             patch.object(flow.time, "sleep") as sleep:
            flow.wait_checks("chat/teste", attempts=2)
        self.assertEqual(run.call_count, 2)
        sleep.assert_called_once()

    def test_confirmed_failed_check_alone_can_trigger_correction(self):
        checks = [
            subprocess.CompletedProcess([], 1, "test\tfail\t10s\turl\n", ""),
            subprocess.CompletedProcess([], 0, "test\tpass\t10s\turl\n", ""),
        ]
        result, executions, publications, staging = self.run_flow(checks)
        self.assertEqual(result["status"], "sucesso")
        self.assertEqual(result["rodadas_correcao"], 1)
        self.assertEqual(executions, 2)
        self.assertEqual(publications, 1)
        self.assertTrue(any(call.args[0] == "push" for call in staging))

    def test_confirmed_failures_remain_limited_to_one_ci_correction(self):
        failed = subprocess.CompletedProcess([], 1, "test\tfail\t10s\turl\n", "")
        result, executions, _, staging = self.run_flow([failed, failed, failed])
        self.assertEqual(result["status"], "falha")
        self.assertEqual(result["ci"], "reprovado")
        self.assertEqual(result["rodadas_correcao"], 1)  # E3-T3: uma correção própria do CI
        self.assertEqual(executions, 2)
        self.assertEqual(sum(call.args[0] == "push" for call in staging), 1)

    def test_unconfirmed_after_real_failure_preserves_used_budget(self):
        failed = subprocess.CompletedProcess([], 1, "test\tfail\t10s\turl\n", "")
        error = subprocess.CompletedProcess([], 1, "", "API unavailable")
        result, executions, _, _ = self.run_flow([failed, error])
        self.assertEqual(result["status"], "falha")
        self.assertEqual(result["rodadas_correcao"], 1)
        self.assertEqual(executions, 2)
        self.assertIn("CI não confirmado", result["motivo"])
        self.assertEqual(result["ci"], "nao_confirmado")


if __name__ == "__main__":
    unittest.main()
