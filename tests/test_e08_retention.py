import importlib.util
import json
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from test_e1t2b_termination import DEMAND, PLAN, PLANNED

spec = importlib.util.spec_from_file_location("retention_flow", Path(__file__).resolve().parents[1] / "scripts/run_e08.py")
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


class RetentionTests(unittest.TestCase):
    def test_unavailable_session_stops_and_preserves_host_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            demand, result = root / "demand", root / "result"
            demand.write_text(DEMAND)
            def fake_run(*args, cwd=None):
                if args[:2] == ("git", "clone"):
                    Path(args[-1]).mkdir()
            argv = ["run_e08.py", "--branch", "chat/teste", "--title", "Teste",
                    "--criteria-count", "2", "--demand", str(demand), "--result", str(result)]
            with patch.object(flow.Path, "home", return_value=root), \
                 patch.object(flow, "prepare_base"), \
                 patch.object(flow, "check_infrastructure"), patch.object(flow, "install_base"), \
                 patch.object(flow, "plan_demand", return_value=PLANNED), \
                 patch.object(flow, "run", side_effect=fake_run), \
                 patch.object(flow, "run_opencode", side_effect=ValueError("sessão indisponível")) as execute, \
                 patch("sys.argv", argv):
                with self.assertRaises(SystemExit):
                    flow.main()
            self.assertEqual(execute.call_count, 1)
            self.assertEqual(json.loads(result.read_text())["codigo"], "SESSION_UNAVAILABLE")

    def test_main_retains_reports_after_controlled_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            demand, result = root / "demand", root / "result"
            demand.write_text(DEMAND)
            run_id = str(uuid.uuid4())
            attempts = []
            contexts = []

            def fake_run(*args, cwd=None):
                if args[:2] == ("git", "clone"):
                    Path(args[-1]).mkdir()
                elif args[0] == "docker":
                    workspace = Path(next(arg.split("src=", 1)[1].split(",dst=", 1)[0]
                                          for arg in args if arg.startswith("type=bind,src=")))
                    n = len(attempts)
                    attempts.append(n)
                    (workspace / ".pandorinha-resultado.json").write_text(json.dumps(
                        {"status": "falha", "etapa": "revisão", "motivo": f"falha {n}"}))
                elif args[0] == "sh":
                    self.fail("falha não deve publicar")

            argv = ["run_e08.py", "--branch", f"chat/demanda-{run_id}", "--title", "Teste",
                    "--criteria-count", "2", "--demand", str(demand), "--result", str(result)]
            def fake_opencode(workspace, prompt, session, execution_id, round_number, observation_context, **kwargs):
                self.assertEqual(session, "ses_test" if attempts else None)
                self.assertEqual(execution_id, run_id)
                self.assertEqual(round_number, len(attempts))
                contexts.append(observation_context)
                fake_run(*flow.opencode_command(workspace, prompt, session, model=kwargs["model"]))
                return "ses_test", 0

            with patch.object(flow.Path, "home", return_value=root), patch.object(flow, "prepare_base"), \
                 patch.object(flow, "check_infrastructure"), patch.object(flow, "install_base"), \
                 patch.object(flow, "plan_demand", return_value=PLANNED), \
                 patch.object(flow, "run", side_effect=fake_run), \
                 patch.object(flow, "run_opencode", side_effect=fake_opencode), patch("sys.argv", argv):
                with self.assertRaises(SystemExit):
                    flow.main()
            archive = root / ".local/state/pandorinha/e08" / run_id
            self.assertEqual(attempts, [0, 1])  # E3-T3: uma correção por task
            self.assertTrue(all(context is contexts[0] for context in contexts))
            self.assertEqual([json.loads((archive / f"tentativa-T1-{n}.json").read_text())["motivo"]
                              for n in attempts], ["falha 0", "falha 1"])
            self.assertEqual(json.loads((archive / "resultado.json").read_text())["rodadas_correcao"], 1)

    def test_invalid_special_reports_are_terminal_without_correction(self):
        # E1-T3: relatório inválido é saída inconclusiva; encerra sem gastar correção.
        for kind in ("fifo", "dir", "grande"):
            with self.subTest(kind):
                result = self.run_with_special_report(kind)
                self.assertEqual(result["codigo"], "OPENCODE_REPORT_INVALID")
                self.assertEqual(result["rodadas_correcao"], 0)

    def run_with_special_report(self, kind):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            demand = root / "demand"
            demand.write_text(DEMAND)
            attempts = []
            def fake_run(*args, cwd=None):
                if args[:2] == ("git", "clone"):
                    Path(args[-1]).mkdir()
                elif args[0] == "docker":
                    workspace = Path(next(arg.split("src=", 1)[1].split(",dst=", 1)[0]
                                          for arg in args if arg.startswith("type=bind,src=")))
                    report = workspace / ".pandorinha-resultado.json"
                    if kind == "fifo":
                        os.mkfifo(report)
                    elif kind == "dir":
                        report.mkdir()
                    else:
                        report.write_bytes(b"x" * (1024 * 1024 + 1))
                    attempts.append(1)
            argv = ["run_e08.py", "--branch", "chat/teste", "--title", "Teste",
                    "--criteria-count", "2", "--demand", str(demand), "--result", str(root / "result")]
            def fake_opencode(workspace, prompt, session, execution_id, round_number, observation_context, **kwargs):
                self.assertEqual(session, "ses_test" if attempts else None)
                self.assertEqual(round_number, len(attempts))
                fake_run(*flow.opencode_command(workspace, prompt, session, model=kwargs["model"]))
                return "ses_test", 0

            with patch.object(flow.Path, "home", return_value=root), patch.object(flow, "prepare_base"), \
                 patch.object(flow, "check_infrastructure"), patch.object(flow, "install_base"), \
                 patch.object(flow, "plan_demand", return_value=PLANNED), \
                 patch.object(flow, "run", side_effect=fake_run), \
                 patch.object(flow, "run_opencode", side_effect=fake_opencode), patch("sys.argv", argv):
                with self.assertRaises(SystemExit):
                    flow.main()
            self.assertEqual(len(attempts), 1)
            return json.loads((root / "result").read_text())

    def test_controlled_failure_preserves_each_report_and_limits_corrections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_id = str(uuid.uuid4())
            archive = flow.ReportArchive(root / "archive", run_id)
            workspace = root / "workspace"
            workspace.mkdir()
            report = workspace / ".pandorinha-resultado.json"
            calls = []

            def execute(previous):
                number = len(calls)
                calls.append(previous)
                report.write_text(json.dumps({"status": "falha", "etapa": "revisão", "motivo": f"falha {number}"}))
                archive.capture(report, number)
                report.unlink()
                return {"status": "falha", "etapa": "revisão", "motivo": f"falha {number}"}

            result = flow.correct_until_ready(execute, limit=2)
            archive.write_result(result)
            self.assertEqual(result["correcoes"], 2)
            self.assertEqual(len(calls), 3)
            for number in range(3):
                saved = archive.directory / f"tentativa-{number}.json"
                self.assertEqual(json.loads(saved.read_text())["motivo"], f"falha {number}")
                self.assertEqual(saved.stat().st_mode & 0o777, 0o600)
            self.assertEqual(archive.directory.stat().st_mode & 0o777, 0o700)
            self.assertEqual(json.loads((archive.directory / "resultado.json").read_text()), result)

    def test_refuses_symlink_and_bounds_retention(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = flow.ReportArchive(root / "archive", str(uuid.uuid4()), limit=2)
            link = root / "link"
            link.symlink_to(root / "missing")
            with self.assertRaises(ValueError):
                archive.capture(link, 0)
            for _ in range(2):
                flow.ReportArchive(root / "archive", str(uuid.uuid4()), limit=2)
            self.assertEqual(len(list((root / "archive").iterdir())), 2)
            self.assertFalse(archive.directory.exists())

    def test_rejects_insecure_archive_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "target").mkdir()
            (root / "archive").symlink_to(root / "target", target_is_directory=True)
            with self.assertRaises((ValueError, OSError)):
                flow.ReportArchive(root / "archive", str(uuid.uuid4()))

    def test_refuses_archive_inside_other_git_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            with self.assertRaises(ValueError):
                flow.ReportArchive(root / "state" / "e08", str(uuid.uuid4()))
