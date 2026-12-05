import contextlib
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_e1t2b_termination import DEMAND, PLAN, PLANNED

spec = importlib.util.spec_from_file_location(
    "infrastructure_flow", Path(__file__).resolve().parents[1] / "scripts/run_e08.py")
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)

IMAGE = "sha256:" + "a" * 64
VOLUME = {"Driver": "local", "Scope": "local", "Options": None,
          "Mountpoint": "/var/lib/docker/volumes/pandorinha-e05-opencode-data/_data"}


class InfrastructureTests(unittest.TestCase):
    def run_probe(self, failure=None, cleanup=None, volume=None):
        calls = []

        def fake(args, **kwargs):
            calls.append((args, kwargs))
            self.assertGreater(kwargs["timeout"], 0)
            self.assertLessEqual(kwargs["timeout"], 30)
            self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)
            key = args[1:3]
            if key == ["info"]:
                output = ""
            elif key == ["image", "inspect"]:
                output = IMAGE + "\n"
            elif key == ["volume", "inspect"]:
                output = json.dumps([VOLUME if volume is None else volume])
            elif args[1] == "run":
                output = ""
            elif args[1] == "ps":
                output = ""
                if cleanup == "owned" and "--filter" in args and any("label=" in a for a in args):
                    name = args[args.index("--filter") + 1].split("^/", 1)[1].removesuffix("$")
                    output = "b" * 12 + " " + name + "\n"
                if cleanup == "collision" and not any("label=" in a for a in args):
                    output = args[args.index("--filter") + 1].split("^/", 1)[1].removesuffix("$") + "\n"
                if cleanup == "unconfirmed":
                    return subprocess.CompletedProcess(args, 1, stdout="SECRET")
            elif args[1] == "rm":
                output = ""
            else:
                self.fail(args)
            if failure and failure[0] == args[1:1 + len(failure[0])]:
                value = failure[1]
                if isinstance(value, BaseException):
                    raise value
                return subprocess.CompletedProcess(args, value, stdout="SECRET")
            return subprocess.CompletedProcess(args, 0, stdout=output)

        with patch.object(flow.subprocess, "run", side_effect=fake):
            try:
                flow.check_infrastructure()
            except BaseException as exc:
                return exc, calls
        return None, calls

    def test_success_is_restricted_metadata_only_and_cleanup_is_confirmed(self):
        error, calls = self.run_probe(cleanup="owned")
        self.assertIsNone(error)
        probe = next(args for args, _ in calls if args[1] == "run")
        self.assertIn("--read-only", probe)
        self.assertEqual(probe[probe.index("--network") + 1], "none")
        self.assertEqual(probe[probe.index("--cap-drop") + 1], "ALL")
        self.assertIn("no-new-privileges", probe)
        self.assertIn("--user", probe)
        self.assertIn("--pids-limit", probe)
        self.assertIn("--memory", probe)
        self.assertIn("--tmpfs", probe)
        self.assertEqual(probe[probe.index("--entrypoint") + 1], "/bin/sh")
        self.assertIn(IMAGE, probe)
        self.assertIn("command -v opencode", probe[-1])
        self.assertNotIn("--version", probe)
        self.assertNotIn("/workspace", " ".join(probe))
        self.assertNotIn("docker.sock", " ".join(probe))
        mount = probe[probe.index("--mount") + 1]
        self.assertEqual(mount, f"type=bind,src={VOLUME['Mountpoint']},dst=/data,readonly")
        for args, kwargs in calls:
            if args[1] == "run":
                self.assertEqual(kwargs["stdout"], subprocess.DEVNULL)
        removed = next(args for args, _ in calls if args[1] == "rm")
        self.assertEqual(removed, ["docker", "rm", "-f", "b" * 12])
        self.assertEqual(calls[-1][0][1], "ps")
        self.assertFalse(any("label=" in a for a in calls[-1][0]))

    def test_prerequisite_failures_stop_before_container_and_never_copy_output(self):
        cases = [
            (["info"], FileNotFoundError("SECRET"), "INFRA_DOCKER_MISSING"),
            (["info"], PermissionError("SECRET"), "INFRA_DOCKER_UNAVAILABLE"),
            (["info"], 1, "INFRA_DOCKER_UNAVAILABLE"),
            (["image", "inspect"], 1, "INFRA_IMAGE_UNAVAILABLE"),
            (["volume", "inspect"], 1, "INFRA_VOLUME_UNAVAILABLE"),
            (["info"], subprocess.TimeoutExpired("SECRET", 10), "INFRA_TIMEOUT"),
        ]
        for command, value, code in cases:
            with self.subTest(code=code, command=command):
                error, calls = self.run_probe((command, value))
                self.assertIsInstance(error, flow.HostFailure)
                self.assertEqual(error.codigo, code)
                self.assertNotIn("SECRET", str(error))
                self.assertFalse(any(args[1] == "run" for args, _ in calls))

    def test_unsupported_or_unsafe_volume_is_not_mounted(self):
        for update in ({"Driver": "other"}, {"Options": {"device": "SECRET"}},
                       {"Mountpoint": "/"}, {"Mountpoint": "/unsafe,path"},
                       {"Mountpoint": ""}):
            with self.subTest(update=update):
                error, calls = self.run_probe(volume={**VOLUME, **update})
                self.assertEqual(error.codigo, "INFRA_VOLUME_UNVERIFIED")
                self.assertFalse(any(args[1] == "run" for args, _ in calls))

    def test_probe_failures_and_timeout_are_cleaned_and_sanitized(self):
        for value, code in [
            (10, "INFRA_CLI_MISSING"), (11, "INFRA_CONFIG_UNAVAILABLE"),
            (12, "INFRA_DATA_UNAVAILABLE"), (125, "INFRA_PROBE_FAILED"),
            (OSError("SECRET"), "INFRA_PROBE_FAILED"),
            (subprocess.TimeoutExpired("SECRET", 30), "INFRA_TIMEOUT"),
        ]:
            with self.subTest(code=code):
                error, calls = self.run_probe((["run"], value), cleanup="owned")
                self.assertEqual(error.codigo, code)
                self.assertNotIn("SECRET", str(error))
                self.assertTrue(any(args[1] == "rm" for args, _ in calls))
                self.assertEqual(calls[-1][0][1], "ps")

    def test_interruption_also_confirms_cleanup(self):
        error, calls = self.run_probe((["run"], KeyboardInterrupt()), cleanup="owned")
        self.assertIsInstance(error, KeyboardInterrupt)
        self.assertEqual(calls[-1][0][1], "ps")
        self.assertTrue(any(args[1] == "rm" for args, _ in calls))

    def test_collision_never_removes_someone_elses_container(self):
        error, calls = self.run_probe((["run"], 125), cleanup="collision")
        self.assertEqual(error.codigo, "INFRA_CLEANUP_UNCONFIRMED")
        self.assertFalse(any(args[1] == "rm" for args, _ in calls))

    def test_unconfirmed_cleanup_blocks_even_success_or_timeout(self):
        for failure in (None, (["run"], subprocess.TimeoutExpired("docker", 30))):
            error, _ = self.run_probe(failure, cleanup="unconfirmed")
            self.assertEqual(error.codigo, "INFRA_CLEANUP_UNCONFIRMED")

    def test_missing_volume_during_probe_cannot_autocreate_a_named_volume(self):
        error, calls = self.run_probe((["run"], 125))
        self.assertEqual(error.codigo, "INFRA_PROBE_FAILED")
        probe = next(args for args, _ in calls if args[1] == "run")
        self.assertNotIn("type=volume", " ".join(probe))
        self.assertNotIn("pandorinha-e05:local", probe)  # no implicit pull on tag removal

    def test_shell_checks_missing_and_empty_files_without_invoking_opencode(self):
        _, calls = self.run_probe()
        script = next(args[-1] for args, _ in calls if args[1] == "run")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config, data = root / "config", root / "data"
            script = script.replace("/etc/opencode/opencode.json", str(config))
            script = script.replace("/data/opencode/opencode.db", str(data))
            environment = {"PATH": tmp}
            def execute():
                return subprocess.run(["/bin/sh", "-c", script], env=environment,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                      timeout=5).returncode
            self.assertEqual(execute(), 10)
            cli = root / "opencode"
            cli.write_text("#!/bin/sh\nexit 99\n")  # presence only, must never run
            cli.chmod(0o700)
            self.assertEqual(execute(), 11)
            config.touch()
            self.assertEqual(execute(), 11)
            config.write_text("{}")
            self.assertEqual(execute(), 12)
            data.touch()
            self.assertEqual(execute(), 12)
            data.write_text("not credentials")
            self.assertEqual(execute(), 0)

    def test_cleanup_only_removes_exact_owned_records_and_confirms_absence(self):
        name, owner = "pandorinha-preflight-test", "test"
        for owned in ("c" * 12 + " other-name\n", "SECRET\n", "c" * 12 + f" {name}\n" * 2):
            with self.subTest(owned=owned), patch.object(
                    flow.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=owned)) as run:
                with self.assertRaises(flow.HostFailure) as raised:
                    flow.cleanup_infrastructure_probe(name, owner)
                self.assertEqual(raised.exception.codigo, "INFRA_CLEANUP_UNCONFIRMED")
                self.assertFalse(any(call.args[0][1] == "rm" for call in run.call_args_list))
        for removal in (subprocess.CompletedProcess([], 1),
                        subprocess.TimeoutExpired("SECRET", 10), OSError("SECRET")):
            with self.subTest(removal=removal), patch.object(flow.subprocess, "run", side_effect=[
                subprocess.CompletedProcess([], 0, stdout="c" * 12 + f" {name}\n"),
                removal,
                subprocess.CompletedProcess([], 0, stdout=""),
            ]):
                flow.cleanup_infrastructure_probe(name, owner)
        for value in (OSError("SECRET"), subprocess.TimeoutExpired("SECRET", 10)):
            with self.subTest(value=value), patch.object(flow.subprocess, "run", side_effect=value):
                with self.assertRaises(flow.HostFailure) as raised:
                    flow.cleanup_infrastructure_probe(name, owner)
                self.assertEqual(raised.exception.codigo, "INFRA_CLEANUP_UNCONFIRMED")
                self.assertNotIn("SECRET", str(raised.exception))

    def test_invalid_image_and_volume_metadata_are_not_accepted(self):
        for target, output, code in (
            ("image", "SECRET", "INFRA_IMAGE_UNAVAILABLE"),
            ("volume", "SECRET", "INFRA_VOLUME_UNVERIFIED"),
            ("volume", "[]", "INFRA_VOLUME_UNVERIFIED"),
            ("volume", "[null]", "INFRA_VOLUME_UNVERIFIED"),
        ):
            def fake(args, **kwargs):
                if args[1] == target:
                    return subprocess.CompletedProcess(args, 0, stdout=output)
                return subprocess.CompletedProcess(args, 0, stdout=IMAGE if args[1] == "image" else "")
            with self.subTest(target=target, output=output), patch.object(flow.subprocess, "run", side_effect=fake):
                with self.assertRaises(flow.HostFailure) as raised:
                    flow.check_infrastructure()
                self.assertEqual(raised.exception.codigo, code)

    def run_install(self, results):
        """Executa install_base com Docker simulado; results define cada docker run."""
        calls = []
        outcomes = iter(results)

        def fake_bounded(args):
            calls.append(args)
            value = next(outcomes)
            if isinstance(value, BaseException):
                raise value
            return subprocess.CompletedProcess(args, value), b"SECRET npm output", None

        tmp = Path(tempfile.mkdtemp(prefix="pandorinha-install-test-"))
        self.addCleanup(__import__("shutil").rmtree, tmp, True)
        workspace = tmp / "workspace"
        (workspace / "chat").mkdir(parents=True)
        (workspace / "chat/package.json").write_text("{}")
        reports = tmp / "reports"
        reports.mkdir(mode=0o700)
        run_id = "00000000-0000-4000-8000-000000000000"
        archive = flow.ReportArchive(reports, run_id)
        error = None
        with patch.object(flow, "run_with_bounded_output", side_effect=fake_bounded):
            try:
                flow.install_base(workspace, archive)
            except BaseException as exc:
                error = exc
        return error, calls, workspace, reports / run_id

    def test_install_failure_is_fixed_infrastructure_failure_with_private_log(self):
        error, calls, workspace, private = self.run_install([1])
        self.assertIsInstance(error, flow.HostFailure)
        self.assertEqual(error.codigo, "INFRA_INSTALL_FAILED")
        self.assertEqual(str(error), flow.INFRASTRUCTURE_MESSAGES["INFRA_INSTALL_FAILED"])
        self.assertNotIn("SECRET", str(error))
        self.assertIsNone(error.__cause__)
        log = private / "validacao-instalacao.log"
        self.assertEqual(log.read_bytes(), b"SECRET npm output")
        self.assertEqual(log.stat().st_mode & 0o777, 0o600)
        self.assertTrue((private / "validacoes-instalacao.json").exists())
        self.assertFalse((private / "validacoes-0.json").exists())

    def test_install_runs_only_npm_ci_isolated_on_a_discarded_snapshot(self):
        error, calls, workspace, private = self.run_install([0])
        self.assertIsNone(error)
        self.assertEqual(len(calls), 1)
        args = calls[0]
        self.assertEqual(args[args.index("--entrypoint") + 1], "npm")
        self.assertEqual(args[-1], "ci")
        self.assertNotIn("--network", args)
        self.assertIn("--read-only", args)
        joined = " ".join(args)
        self.assertIn("dst=/workspace,readonly", joined)
        self.assertNotIn(str(workspace) + ",", joined)
        self.assertNotIn("opencode-data", joined)
        self.assertNotIn("/data", joined)
        # E2-T2: só o node_modules instalado é entregue ao desenvolvedor.
        self.assertEqual(sorted(p.name for p in (workspace / "chat").iterdir()), ["node_modules", "package.json"])
        records = json.loads((private / "validacoes-instalacao.json").read_text())
        self.assertEqual([r["comando"] for r in records], [["npm", "ci"]])

    def test_install_timeout_blocks_and_cleanup_failure_propagates(self):
        with patch.object(flow.subprocess, "run",
                          return_value=subprocess.CompletedProcess([], 0)):
            error, _, _, _ = self.run_install([subprocess.TimeoutExpired("npm", 600)])
        self.assertEqual(error.codigo, "INFRA_INSTALL_FAILED")
        with patch.object(flow.subprocess, "run",
                          return_value=subprocess.CompletedProcess([], 1)):
            error, _, _, _ = self.run_install([subprocess.TimeoutExpired("npm", 600)])
        self.assertEqual(error.codigo, "VALIDATION_CLEANUP_FAILED")

    def test_install_capture_error_is_fixed_failure(self):
        error, _, _, _ = self.run_install([OSError("SECRET")])
        self.assertEqual(error.codigo, "INFRA_INSTALL_FAILED")
        self.assertNotIn("SECRET", str(error))

    def test_default_validations_still_run_all_commands(self):
        calls = []

        def fake_bounded(args):
            calls.append(args)
            return subprocess.CompletedProcess(args, 0), b"", None

        tmp = Path(tempfile.mkdtemp(prefix="pandorinha-install-test-"))
        self.addCleanup(__import__("shutil").rmtree, tmp, True)
        (tmp / "workspace/chat").mkdir(parents=True)
        reports = tmp / "reports"
        reports.mkdir(mode=0o700)
        archive = flow.ReportArchive(reports, "00000000-0000-4000-8000-000000000001")
        with patch.object(flow, "run_with_bounded_output", side_effect=fake_bounded):
            outcome = flow.run_validations(tmp / "workspace", archive, 0)
        self.assertEqual(outcome["status"], "sucesso")
        self.assertEqual(
            [(a[a.index("--entrypoint") + 1], a[a.index("pandorinha-e05:local") + 1:]) for a in calls],
            [(c[0], list(c[1:])) for _, c in flow.VALIDATIONS])

    def test_main_gate_blocks_every_failure_before_developer_or_corrections(self):
        for code in ("INFRA_DOCKER_MISSING", "INFRA_DOCKER_UNAVAILABLE",
                     "INFRA_IMAGE_UNAVAILABLE", "INFRA_VOLUME_UNAVAILABLE",
                     "INFRA_VOLUME_UNVERIFIED", "INFRA_CLI_MISSING",
                     "INFRA_CONFIG_UNAVAILABLE", "INFRA_DATA_UNAVAILABLE",
                     "INFRA_PROBE_FAILED", "INFRA_TIMEOUT", "INFRA_CLEANUP_UNCONFIRMED",
                     "LOCAL_CHANGES", "INFRA_INSTALL_FAILED"):
            with self.subTest(code=code), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                demand = root / "demand"
                demand.write_text(DEMAND)
                argv = ["flow", "--branch", "chat/teste", "--title", "Teste",
                        "--criteria-count", "2", "--demand", str(demand), "--result", str(root / "result")]
                failure = flow.HostFailure(code, "Diagnóstico fixo.")
                with contextlib.ExitStack() as stack:
                    stack.enter_context(patch("sys.argv", argv))
                    stack.enter_context(patch.object(flow.Path, "home", return_value=root))
                    base = stack.enter_context(patch.object(flow, "prepare_base"))
                    probe = stack.enter_context(patch.object(flow, "check_infrastructure"))
                    developer = stack.enter_context(patch.object(flow, "run_opencode"))
                    correct = stack.enter_context(patch.object(flow, "correct_until_ready"))
                    clone = stack.enter_context(patch.object(flow, "run"))
                    install = stack.enter_context(patch.object(flow, "install_base"))
                    stack.enter_context(patch.object(flow, "plan_demand", return_value=PLANNED))
                    events = stack.enter_context(patch.object(flow, "progress"))
                    if code == "INFRA_INSTALL_FAILED":
                        clone.side_effect = lambda *a, **k: (
                            Path(a[-1]).mkdir() if a[:2] == ("git", "clone") else None)
                        install.side_effect = failure
                    else:
                        (base if code == "LOCAL_CHANGES" else probe).side_effect = failure
                    with self.assertRaises(SystemExit):
                        flow.main()
                    developer.assert_not_called()
                    correct.assert_not_called()
                    if code == "INFRA_INSTALL_FAILED":
                        install.assert_called_once()
                    else:
                        clone.assert_not_called()
                        install.assert_not_called()
                    if code == "LOCAL_CHANGES":
                        probe.assert_not_called()
                    self.assertEqual(events.call_args_list[-1].args[:2], ("preparação", "falhou"))
                result = json.loads((root / "result").read_text())
                self.assertEqual(result["codigo"], code)
                self.assertEqual(result["etapa"], "preparação")
                self.assertEqual(result["rodadas_correcao"], 0)
                self.assertNotIn("pr", result)

    def test_main_success_reaches_developer_once_after_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            demand = root / "demand"
            demand.write_text(DEMAND)
            order = []

            def clone(*args, **kwargs):
                if args[:2] == ("git", "clone"):
                    Path(args[-1]).mkdir()

            def developer(*args, **kwargs):
                order.append("developer")
                # Stop at the boundary: no actual provider, validation or publication.
                raise flow.HostFailure("TEST_STOP", "Fim da observação.")

            with patch("sys.argv", ["flow", "--branch", "chat/teste", "--title", "Teste",
                                   "--criteria-count", "2", "--demand", str(demand), "--result", str(root / "result")]), \
                 patch.object(flow.Path, "home", return_value=root), \
                 patch.object(flow, "prepare_base", side_effect=lambda *a: order.append("base")), \
                 patch.object(flow, "check_infrastructure", side_effect=lambda: order.append("probe")), \
                 patch.object(flow, "run", side_effect=clone), \
                 patch.object(flow, "install_base", side_effect=lambda *a: order.append("install")), \
                 patch.object(flow, "plan_demand", return_value=PLANNED), \
                 patch.object(flow, "run_opencode", side_effect=developer) as agent:
                with self.assertRaises(SystemExit):
                    flow.main()
            self.assertEqual(order, ["base", "probe", "install", "developer"])
            agent.assert_called_once()
