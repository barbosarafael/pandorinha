import importlib.util
import os
import subprocess
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "e1t2a_flow", Path(__file__).resolve().parents[1] / "scripts" / "run_e08.py"
)
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)

START = b'{"type":"step_start","sessionID":"ses_abc123"}\n'


class FakeProcess:
    """Docker CLI client: stdout stays open until it exits or is killed."""

    def __init__(self, command, output=b"", exits=True):
        self.command = command
        self.killed = False
        read, self._write = os.pipe()
        self.stdout = os.fdopen(read, "rb")
        os.write(self._write, output)
        self._exited = threading.Event()
        if exits:
            self._exit()

    def _exit(self):
        if not self._exited.is_set():
            os.close(self._write)
            self._exited.set()

    def kill(self):
        self.killed = True
        self._exit()

    def poll(self):
        return (-9 if self.killed else 0) if self._exited.is_set() else None

    def wait(self, timeout=None):
        if not self._exited.wait(timeout):
            raise subprocess.TimeoutExpired("docker", timeout)
        return self.poll()


class DockerCalls:
    """Fake `docker rm -f` / `docker ps` used to confirm container absence."""

    def __init__(self, remaining=""):
        self.calls = []
        self.remaining = remaining

    def __call__(self, args, **kwargs):
        self.calls.append(args)
        self.kwargs = kwargs
        if args[:2] == ["docker", "ps"]:
            return subprocess.CompletedProcess(args, 0, self.remaining, "")
        return subprocess.CompletedProcess(args, 0, "", "")

    def removed(self):
        return [call for call in self.calls if call[:3] == ["docker", "rm", "-f"]]


def name_of(command):
    return command[command.index("--name") + 1]


class OpenCodeTimeoutTests(unittest.TestCase):
    def run_with(self, process_kwargs, remaining="", timeout=0.2):
        created = []

        def popen(command, **kwargs):
            created.append(FakeProcess(command, **process_kwargs))
            return created[-1]

        docker = DockerCalls(remaining)
        with patch.object(flow.subprocess, "Popen", popen), \
                patch.object(flow.subprocess, "run", docker):
            started = time.monotonic()
            try:
                result = flow.run_opencode("/workspace", "demand", None, "run-1", 0,
                                           timeout=timeout, model="openai/x")
                error = None
            except Exception as exc:
                result, error = None, exc
            elapsed = time.monotonic() - started
        return result, error, created[0], docker, elapsed

    def test_normal_success_does_not_remove_container(self):
        result, error, process, docker, _ = self.run_with({"output": START})
        self.assertIsNone(error)
        self.assertEqual(result, ("ses_abc123", 0))
        self.assertFalse(process.killed)
        self.assertEqual(docker.removed(), [])
        self.assertTrue(name_of(process.command).endswith("-run"))

    def test_timeout_with_confirmed_removal(self):
        _, error, process, docker, elapsed = self.run_with({"output": START, "exits": False})
        self.assertIsInstance(error, flow.HostFailure)
        self.assertEqual(error.codigo, "OPENCODE_TIMEOUT")
        self.assertEqual(str(error), flow.INFRASTRUCTURE_MESSAGES["OPENCODE_TIMEOUT"])
        self.assertTrue(process.killed)
        self.assertEqual(docker.removed(), [["docker", "rm", "-f", name_of(process.command)]])
        self.assertLess(elapsed, 5)

    def test_silent_process_also_expires(self):
        _, error, process, _, elapsed = self.run_with({"exits": False})
        self.assertEqual(error.codigo, "OPENCODE_TIMEOUT")
        self.assertTrue(process.killed)
        self.assertLess(elapsed, 5)

    def test_timeout_with_container_still_present_is_unconfirmed(self):
        _, error, process, _, _ = self.run_with(
            {"exits": False}, remaining="pandorinha-e08-x-run\n")
        self.assertEqual(error.codigo, "OPENCODE_STOP_UNCONFIRMED")
        self.assertTrue(process.killed)

    def test_timeout_is_not_reported_as_startup_failure(self):
        # Killed client exits nonzero with a partial stream: still a timeout.
        _, error, _, _, _ = self.run_with({"output": b'{"type":"st', "exits": False})
        self.assertNotIsInstance(error, flow.OpenCodeStartupError)
        self.assertEqual(error.codigo, "OPENCODE_TIMEOUT")

    def test_rm_failure_makes_stop_unconfirmed(self):
        created = []

        def popen(command, **kwargs):
            created.append(FakeProcess(command, exits=False))
            return created[-1]

        def run(args, **kwargs):
            raise subprocess.TimeoutExpired(args, kwargs.get("timeout"))

        with patch.object(flow.subprocess, "Popen", popen), \
                patch.object(flow.subprocess, "run", run):
            with self.assertRaises(flow.HostFailure) as raised:
                flow.run_opencode("/workspace", "demand", None, timeout=0.2, model="openai/x")
        self.assertEqual(raised.exception.codigo, "OPENCODE_STOP_UNCONFIRMED")

    def test_unexpected_read_error_stops_live_client_immediately(self):
        created = []

        def popen(command, **kwargs):
            created.append(FakeProcess(command, exits=False))
            return created[-1]

        docker = DockerCalls()
        with patch.object(flow.subprocess, "Popen", popen), \
                patch.object(flow.subprocess, "run", docker), \
                patch.object(flow, "session_id_from_events", side_effect=RuntimeError("leitura")):
            started = time.monotonic()
            with self.assertRaisesRegex(RuntimeError, "leitura"):
                flow.run_opencode("/workspace", "demand", None, timeout=60, model="openai/x")
            elapsed = time.monotonic() - started
        self.assertTrue(created[0].killed)
        self.assertEqual(len(docker.removed()), 1)
        self.assertLess(elapsed, 5)

    def test_verify_session_is_bounded_and_uses_distinct_name(self):
        docker = DockerCalls()
        verify_calls = []

        def run(args, **kwargs):
            if "api" in args:
                verify_calls.append((args, kwargs))
                raise subprocess.TimeoutExpired(args, kwargs.get("timeout"))
            return docker(args, **kwargs)

        with patch.object(flow.subprocess, "run", run):
            with self.assertRaises(flow.HostFailure) as raised:
                flow.verify_session("/workspace", "ses_abc123", "run-1", 1)
        self.assertEqual(raised.exception.codigo, "OPENCODE_TIMEOUT")
        command, kwargs = verify_calls[0]
        self.assertIsNotNone(kwargs.get("timeout"))
        self.assertTrue(name_of(command).endswith("-verify"))
        self.assertEqual(docker.removed(), [["docker", "rm", "-f", name_of(command)]])

    def test_verify_and_run_names_do_not_collide(self):
        verify = flow.opencode_container_name("run-1", 1, "verify")
        run = flow.opencode_container_name("run-1", 1, "run")
        self.assertNotEqual(verify, run)
        self.assertRegex(run, r"^[a-zA-Z0-9][a-zA-Z0-9_.-]+$")

    def test_timeout_messages_exist_for_chat(self):
        for code in ("OPENCODE_TIMEOUT", "OPENCODE_STOP_UNCONFIRMED"):
            self.assertIn(code, flow.INFRASTRUCTURE_MESSAGES)


if __name__ == "__main__":
    unittest.main()
