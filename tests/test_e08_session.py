import importlib.util
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "session_flow", Path(__file__).resolve().parents[1] / "scripts" / "run_e08.py"
)
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


class SessionTests(unittest.TestCase):
    def test_session_events_require_one_valid_top_level_id(self):
        event = lambda sid: json.dumps({"type": "step_start", "sessionID": sid}).encode() + b"\n"
        sid = "ses_abc123"
        self.assertEqual(flow.session_id_from_events(io.BytesIO(event(sid) * 2)), sid)
        for data in (b"", b"not json\n", event(sid) + event("ses_other"),
                     event("--bad"), b'{"type":"step_start"}\n'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                flow.session_id_from_events(io.BytesIO(data))

    def test_stream_skips_oversized_tool_event_after_identifying_session(self):
        start = b'{"type":"step_start","sessionID":"ses_abc123"}\n'
        tool = json.dumps({"type": "tool_use", "sessionID": "ses_abc123",
                           "part": {"output": "x" * (1024 * 1024 + 2)}}).encode() + b"\n"
        self.assertEqual(flow.session_id_from_events(io.BytesIO(start + tool)), "ses_abc123")

    def test_error_event_without_session_reports_startup_failure(self):
        with self.assertRaisesRegex(flow.OpenCodeStartupError, "inicialização"):
            flow.session_id_from_events(io.BytesIO(b'{"type":"error","sessionID":""}\n'))

    @patch.object(flow.subprocess, "Popen")
    def test_nonzero_process_without_events_reports_startup_failure(self, popen):
        process = popen.return_value
        process.stdout = io.BytesIO(b"")
        process.wait.return_value = 1
        with self.assertRaises(flow.OpenCodeStartupError):
            flow.run_opencode("/workspace", "demand", None, model="openai/x")

    def test_resume_command_uses_specific_session_and_never_continue(self):
        initial = flow.opencode_command("/workspace", "demand", None, model="openai/x")
        resumed = flow.opencode_command("/workspace", "correction", "ses_abc123", model="openai/x")
        self.assertIn("--format", initial)
        self.assertNotIn("--session", initial)
        self.assertEqual(resumed[resumed.index("--session") + 1], "ses_abc123")
        self.assertNotIn("--continue", resumed)

    @patch.object(flow, "verify_session")
    @patch.object(flow, "subprocess")
    def test_missing_session_does_not_start_correction(self, subprocess, verify):
        verify.side_effect = ValueError("unavailable")
        with self.assertRaises(ValueError):
            flow.run_opencode("/workspace", "correction", "ses_abc123", model="openai/x")
        subprocess.Popen.assert_not_called()

    @patch.object(flow, "verify_session")
    @patch.object(flow.subprocess, "Popen")
    def test_divergent_resumed_session_with_nonzero_exit_keeps_session_error(self, popen, verify):
        popen.return_value.stdout = io.BytesIO(
            b'{"type":"step_start","sessionID":"ses_other"}\n')
        popen.return_value.wait.return_value = 1
        with self.assertRaisesRegex(ValueError, "Sessão OpenCode divergente") as raised:
            flow.run_opencode("/workspace", "correction", "ses_abc123", model="openai/x")
        self.assertNotIsInstance(raised.exception, flow.OpenCodeStartupError)


if __name__ == "__main__":
    unittest.main()
