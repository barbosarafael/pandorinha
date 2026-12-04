import importlib.util
import fcntl
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from subprocess import CompletedProcess


SPEC = importlib.util.spec_from_file_location(
    "flow", Path(__file__).resolve().parents[1] / "scripts" / "run_e08.py"
)
flow = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = flow
SPEC.loader.exec_module(flow)


class FlowTests(unittest.TestCase):
    def test_prepare_base_with_real_repositories(self):
        def git(repo, *args):
            return subprocess.check_output(["git", "-C", str(repo), *args], stderr=subprocess.STDOUT).decode().strip()

        for scenario in ("equal", "behind", "ahead", "diverged", "dirty",
                         "ignored", "remote_failure", "other_branch", "other_equal"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                remote, local = root / "remote", root / "local"
                subprocess.run(["git", "init", "-q", "--initial-branch=base", str(remote)], check=True)
                git(remote, "config", "user.name", "Test")
                git(remote, "config", "user.email", "test@example.invalid")
                (remote / ".gitignore").write_text("ignored\n")
                (remote / "tracked").write_text("initial")
                git(remote, "add", ".")
                git(remote, "commit", "-qm", "initial")
                subprocess.run(["git", "clone", "-q", str(remote), str(local)], check=True)
                git(local, "config", "user.name", "Test")
                git(local, "config", "user.email", "test@example.invalid")
                git(local, "remote", "remove", "origin")
                if scenario in ("other_branch", "other_equal"):
                    git(local, "switch", "-qc", "other")
                if scenario in ("ahead", "diverged"):
                    (local / "local").write_text("local")
                    git(local, "add", "local")
                    git(local, "commit", "-qm", "local")
                if scenario in ("behind", "diverged", "ignored", "other_branch"):
                    name = "ignored" if scenario == "ignored" else "remote"
                    (remote / name).write_text("remote")
                    git(remote, "add", "-f", name)
                    git(remote, "commit", "-qm", "remote")
                if scenario == "dirty":
                    (local / "tracked").write_text("local change")
                if scenario == "ignored":
                    (local / "ignored").write_text("keep me")
                before = git(local, "rev-parse", "refs/heads/base")
                url = str(root / "missing") if scenario == "remote_failure" else str(remote)
                if scenario in ("equal", "behind", "other_equal"):
                    flow.prepare_base(local, "base", url)
                    self.assertEqual(git(local, "rev-parse", "refs/heads/base"),
                                     git(remote, "rev-parse", "refs/heads/base"))
                else:
                    with self.assertRaises((RuntimeError, subprocess.CalledProcessError)) as caught:
                        flow.prepare_base(local, "base", url)
                    expected = {"dirty": "LOCAL_CHANGES", "ahead": "BASE_AHEAD_OR_DIVERGED",
                                "diverged": "BASE_AHEAD_OR_DIVERGED",
                                "remote_failure": "REMOTE_BASE_FETCH_FAILED"}
                    if scenario in expected:
                        self.assertEqual(caught.exception.codigo, expected[scenario])
                    self.assertEqual(git(local, "rev-parse", "refs/heads/base"), before)
                if scenario == "dirty":
                    self.assertEqual((local / "tracked").read_text(), "local change")
                if scenario == "ignored":
                    self.assertEqual((local / "ignored").read_text(), "keep me")

    def test_container_prompt_assigns_remote_ci_to_host_in_both_rounds(self):
        for previous in (None, {"status": "falha", "etapa": "CI", "motivo": "check falhou"}):
            with self.subTest(previous=previous):
                prompt = flow.container_prompt("Confirme o CI remoto.", previous)
                self.assertIn("CI remoto é responsabilidade do host", prompt)
                self.assertIn("pendência do CI remoto não impede o sucesso local", prompt)
                self.assertIn("não consulte", prompt)
                if previous:
                    self.assertIn("check falhou", prompt)

    def test_prompt_scopes_approval_and_distinguishes_validation_layers(self):
        for previous in (None, {"status": "falha", "etapa": "testes", "motivo": "falhou"}):
            with self.subTest(previous=previous):
                prompt = flow.container_prompt("Demanda", previous)
                for clause in (
                    "plano técnico derivado",
                    "decisão material não autorizada",
                    "relate a pendência ao host",
                    "testes de desenvolvimento pertinentes",
                    "validação obrigatória do host",
                    "não repita automaticamente toda a suíte",
                    "A pendência da validação obrigatória do host não impede o sucesso local",
                    "não constitui aprovação nem autoriza publicação",
                    "CI remoto é responsabilidade do host",
                ):
                    self.assertIn(clause, prompt)
                self.assertNotIn("Execute os testes locais aplicáveis ao CI.", prompt)

    def test_container_prompt_requires_sequential_validation_in_all_rounds(self):
        for previous in (None, {"status": "falha", "etapa": "testes", "motivo": "falhou"}):
            with self.subTest(previous=previous):
                prompt = flow.container_prompt("Demanda", previous)
                for clause in (
                    "Execute validações sequenciais: testes, TypeScript, build e demais verificações "
                    "aplicáveis, uma por vez; aguarde o término de cada execução antes da próxima.",
                    "Isso vale também para rodadas de correção e tarefas delegadas a subagentes ECC: "
                    "não instrua agentes diferentes a executar validações simultaneamente.",
                ):
                    self.assertIn(clause, prompt)

    def test_container_prompt_explains_docker_and_host_validation_in_all_rounds(self):
        for demand in ("Confirme o CI remoto.", "Exige validação obrigatória adicional no host."):
            for previous in (None, {"status": "falha", "etapa": "testes", "motivo": "falhou"}):
                with self.subTest(demand=demand, previous=previous):
                    prompt = flow.container_prompt(demand, previous)
                    for clause in (
                        "Você já está executando dentro do Docker restrito do Pandorinha.",
                        "Validações realizadas neste ambiente satisfazem requisitos de execução "
                        "no Docker quando correspondem ao cenário solicitado.",
                        "Não inicie contêineres aninhados nem exija acesso ao daemon ou socket Docker.",
                        "Identifique separadamente validações adicionais que dependam do host; "
                        "exceto a validação obrigatória posterior do host e a confirmação do CI remoto, "
                        "não declare sucesso se um "
                        "requisito obrigatório permanecer pendente, não executado, malsucedido "
                        "ou sem evidência equivalente.",
                    ):
                        self.assertIn(clause, prompt)

    def test_container_report_accepts_only_local_stages_without_changing_status(self):
        for status in ("sucesso", "falha"):
            for stage in ("implementação", "revisão", "testes", "execução"):
                report = {"status": status, "etapa": stage, "motivo": "resultado local"}
                with self.subTest(report=report):
                    self.assertEqual(flow.validate_container_report(report), report)
        for report in (
            {"status": "sucesso", "etapa": "CI", "motivo": "pendente"},
            {"status": "falha", "etapa": "CI", "motivo": "pendente"},
            {"status": "sucesso", "etapa": "publicação", "motivo": "pendente"},
            {"status": "falha", "etapa": "testes", "motivo": " "},
            {"status": "sucesso", "etapa": "desconhecida", "motivo": "ok"},
            {"status": "talvez", "etapa": "testes", "motivo": "ok"},
            [],
        ):
            with self.subTest(report=report), self.assertRaises(ValueError):
                flow.validate_container_report(report)

    def test_second_process_fails_before_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            demand, result = root / "demand", root / "result.json"
            demand.write_text("Uma demanda")
            lock_path = root / f"pandorinha-e08-{os.getuid()}.lock"
            with lock_path.open("w") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                proc = subprocess.run(
                    [sys.executable, str(SPEC.origin), "--branch", "chat/teste",
                     "--title", "Teste", "--demand", str(demand), "--result", str(result)],
                    env={**os.environ, "TMPDIR": tmp, "PANDORINHA_CHAT_EVENTS": "1"},
                    text=True, capture_output=True,
                )
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(json.loads(result.read_text())["etapa"], "preparação")
            self.assertIn("demanda em andamento", json.loads(result.read_text())["motivo"])
            self.assertNotIn('"execução"', proc.stdout)

    @patch("time.sleep")
    @patch("flow.subprocess.run")
    def test_wait_checks_supports_installed_gh(self, run, sleep):
        run.side_effect = [
            CompletedProcess([], 1, "test\tpending\t0\turl\n", ""),
            CompletedProcess([], 0, "test\tpass\t5s\turl\n", ""),
        ]
        flow.wait_checks("feat/test", attempts=2)
        self.assertEqual(run.call_count, 2)
        self.assertNotIn("--watch", run.call_args.args[0])
        sleep.assert_called_once()

    @patch("flow.subprocess.run")
    def test_timeout_ci_has_host_code(self, run):
        run.return_value = CompletedProcess([], 1, "test\tpending\t0\turl\n", "")
        with self.assertRaises(TimeoutError) as caught:
            flow.wait_checks("feat/test", attempts=1)
        self.assertEqual(caught.exception.codigo, "CI_TIMEOUT")

    @patch("flow.subprocess.run")
    def test_hung_ci_query_respects_five_minute_deadline(self, run):
        run.side_effect = subprocess.TimeoutExpired("gh", 300)
        with self.assertRaises(TimeoutError) as caught:
            flow.wait_checks("feat/test")
        self.assertEqual(caught.exception.codigo, "CI_TIMEOUT")
        self.assertGreater(run.call_args.kwargs["timeout"], 0)
        self.assertLessEqual(run.call_args.kwargs["timeout"], 300)

    @patch("time.sleep")
    @patch("flow.subprocess.run")
    def test_pending_exit_eight_is_not_a_query_failure(self, run, sleep):
        run.side_effect = [
            CompletedProcess([], 8, "test\tpending\t0\turl\n", ""),
            CompletedProcess([], 0, "test\tpass\t5s\turl\n", ""),
        ]
        flow.wait_checks("feat/test", attempts=2)
        self.assertEqual(run.call_count, 2)
        sleep.assert_called_once()

    @patch("flow.time.monotonic", side_effect=[1000, 1000, 1299, 1300])
    @patch("flow.time.sleep")
    @patch("flow.subprocess.run")
    def test_slow_queries_and_sleep_share_one_deadline(self, run, sleep, clock):
        run.return_value = CompletedProcess([], 1, "test\tpending\t0\turl\n", "")
        with self.assertRaises(TimeoutError):
            flow.wait_checks("feat/test")
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.kwargs["timeout"], 300)
        sleep.assert_called_once_with(1)

    @patch("flow.subprocess.check_output")
    @patch("flow.subprocess.run")
    def test_remote_confirmation_failure_has_host_code(self, run, output):
        output.side_effect = [b"", b"abc", b"abc", subprocess.CalledProcessError(1, "git")]
        with self.assertRaises(RuntimeError) as caught:
            flow.prepare_base(Path("/tmp"), "base", "remote")
        self.assertEqual(caught.exception.codigo, "REMOTE_BASE_CONFIRM_FAILED")

    def test_publisher_configures_remote_for_gh_after_isolation(self):
        publisher = (Path(__file__).resolve().parents[1] / "scripts" / "publish_e07.sh").read_text()
        self.assertIn("git remote add origin https://github.com/barbosarafael/pandorinha.git", publisher)
        self.assertLess(publisher.index("git remote add origin"), publisher.index("gh pr create"))

    def test_branch_names_are_restricted(self):
        self.assertTrue(flow.valid_branch("feat/documentacao-util"))
        for branch in ("main", "-bad", "feat/../main", "x;echo", "feat/a.lock", "feat//x"):
            self.assertFalse(flow.valid_branch(branch), branch)

    def test_sync_applies_additions_changes_and_deletions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, target = root / "source", root / "target"
            source.mkdir()
            target.mkdir()
            subprocess.run(["git", "init", "-q", str(target)], check=True)
            (source / "new").write_text("new")
            (source / "changed").write_text("after")
            (target / "changed").write_text("before")
            (target / "deleted").write_text("old")
            flow.sync_workspace(source, target)
            self.assertEqual((target / "new").read_text(), "new")
            self.assertEqual((target / "changed").read_text(), "after")
            self.assertFalse((target / "deleted").exists())
            self.assertTrue((target / ".git").is_dir())

    def test_rejects_symlinks_and_git_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, target = root / "source", root / "target"
            source.mkdir()
            target.mkdir()
            subprocess.run(["git", "init", "-q", str(target)], check=True)
            (source / "link").symlink_to("/etc/passwd")
            with self.assertRaises(ValueError):
                flow.sync_workspace(source, target)
            (source / "link").unlink()
            (source / ".git").mkdir()
            with self.assertRaises(ValueError):
                flow.sync_workspace(source, target)

    def test_sync_respects_gitignore_but_keeps_tracked_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, target = root / "source", root / "target"
            source.mkdir()
            target.mkdir()
            subprocess.run(["git", "init", "-q", str(target)], check=True)
            (target / "tracked.log").write_text("before")
            subprocess.run(["git", "add", "tracked.log"], cwd=target, check=True)
            (source / ".gitignore").write_text(
                "chat/node_modules/\nchat/.next/\n*.log\n!important.log\n"
            )
            (source / "tracked.log").write_text("after")
            (source / "ignored.log").write_text("ignored")
            (source / "important.log").write_text("included")
            (source / "chat/node_modules/.bin").mkdir(parents=True)
            (source / "chat/node_modules/.bin/tsc").symlink_to("../typescript")
            (source / "chat/.next").mkdir()
            (source / "chat/.next/output").write_text("generated")
            flow.sync_workspace(source, target)
            self.assertEqual((target / "tracked.log").read_text(), "after")
            self.assertEqual((target / "important.log").read_text(), "included")
            self.assertFalse((target / "ignored.log").exists())
            self.assertFalse((target / "chat/node_modules").exists())
            self.assertFalse((target / "chat/.next").exists())

    def test_sync_rejects_eligible_symlinks_even_if_tracked_and_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, target = root / "source", root / "target"
            source.mkdir()
            target.mkdir()
            subprocess.run(["git", "init", "-q", str(target)], check=True)
            (target / "tracked.log").write_text("before")
            subprocess.run(["git", "add", "tracked.log"], cwd=target, check=True)
            (source / ".gitignore").write_text("*.log\n")
            for name in ("tracked.log", "eligible"):
                link = source / name
                link.symlink_to("/etc/passwd")
                with self.subTest(name=name), self.assertRaises(ValueError):
                    flow.sync_workspace(source, target)
                link.unlink()


if __name__ == "__main__":
    unittest.main()
