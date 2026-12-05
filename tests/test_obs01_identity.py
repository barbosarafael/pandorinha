import importlib.util
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "obs01_identity", Path(__file__).resolve().parents[1] / "scripts" / "run_e08.py"
)
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


def event(call="call_one", session="ses_abc", message="msg_one"):
    return {"type": "tool_use", "sessionID": session,
            "part": {"type": "tool", "tool": "shell", "id": call,
                     "messageID": message, "sessionID": session,
                     "state": {"status": "completed", "output": "SECRET"}}}


class IdentityTests(unittest.TestCase):
    def emitter(self):
        emitter = object.__new__(flow.ObservationEmitter)
        emitter.events = flow.queue.Queue(maxsize=4)
        return emitter

    def test_same_call_deduplicated_across_rounds_distinct_call_is_not(self):
        context = flow.ObservationContext()
        emitter = self.emitter()
        emitter(event(), None, 0, None, context)
        emitter(event(), None, 1, None, context)
        emitter(event("call_two"), None, 2, None, context)
        self.assertEqual(emitter.events.qsize(), 2)
        first = json.loads(emitter.events.get().decode().split(" ", 1)[1])
        second = json.loads(emitter.events.get().decode().split(" ", 1)[1])
        self.assertNotEqual(first["atividade_id"], second["atividade_id"])
        self.assertNotIn("call_one", json.dumps(first))
        self.assertNotIn("SECRET", json.dumps(first))

    def test_stable_ids_are_isolated_per_execution_and_unambiguous(self):
        a, b = flow.ObservationContext(), flow.ObservationContext()
        self.assertEqual(a.activity_id(event()), a.activity_id(event()))
        self.assertNotEqual(a.activity_id(event()), b.activity_id(event()))
        self.assertNotEqual(a.activity_id(event("c", message="ab")),
                            a.activity_id(event("bc", message="a")))

    def test_full_queue_does_not_mark_and_limit_suppresses_all(self):
        context = flow.ObservationContext()
        emitter = self.emitter()
        emitter.events = flow.queue.Queue(maxsize=1)
        emitter.events.put_nowait(b"full")
        emitter(event(), None, 0, None, context)
        emitter.events.get()
        emitter(event(), None, 0, None, context)
        self.assertEqual(emitter.events.qsize(), 1)
        emitter.events.get()
        with patch.object(flow, "OBSERVATION_ID_LIMIT", 1):
            emitter(event("new"), None, 0, None, context)
            missing = event()
            del missing["part"]["id"]
            emitter(missing, None, 0, None, context)
        self.assertTrue(emitter.events.empty())

    def test_missing_identity_and_key_are_unknown(self):
        context = flow.ObservationContext()
        missing = event()
        del missing["part"]["id"]
        self.assertIsNone(context.activity_id(missing))
        with patch.object(flow.os, "urandom", side_effect=OSError):
            context = flow.ObservationContext()
        self.assertIsNone(context.activity_id(event()))

    def test_exact_limit_and_unknown_identity_after_saturation(self):
        context = flow.ObservationContext()
        emitter = self.emitter()
        for number in range(flow.OBSERVATION_ID_LIMIT):
            emitter(event(str(number)), None, 0, None, context)
            emitter.events.get_nowait()
        self.assertEqual(len(context.seen), 4096)
        missing = event()
        del missing["part"]["id"]
        emitter(missing, None, 1, None, context)
        emitter(event("other"), None, 1, None, context)
        self.assertTrue(emitter.events.empty())

    def test_context_propagates_across_real_run_opencode_calls(self):
        context, emitter = flow.ObservationContext(), self.emitter()
        payload = (json.dumps(event()) + "\n").encode()
        with patch.object(flow, "observation_emitter", return_value=emitter), \
             patch.object(flow, "verify_session"), patch.object(flow.subprocess, "Popen") as popen:
            for round_number in (0, 1):
                popen.return_value.stdout = io.BytesIO(payload)
                popen.return_value.wait.return_value = 0
                self.assertEqual(flow.run_opencode("/workspace", "prompt", "ses_abc",
                                                  None, round_number, context, model="openai/x"), ("ses_abc", 0))
        self.assertEqual(emitter.events.qsize(), 1)

    def test_nested_session_mismatch_not_emitted(self):
        emitter = self.emitter()
        mismatch = event()
        mismatch["part"]["sessionID"] = "ses_wrong"
        emitter(mismatch, None, 0, None, flow.ObservationContext())
        del mismatch["part"]["sessionID"]
        emitter(mismatch, None, 0, None, flow.ObservationContext())
        self.assertTrue(emitter.events.empty())

    def test_resumed_session_checked_before_both_callbacks(self):
        observed = []
        line = (json.dumps(event(session="ses_wrong")) + "\n").encode()
        with self.assertRaises(ValueError):
            flow.session_id_from_events(
                io.BytesIO(line), observer=lambda e: observed.append(e),
                timestamped_observer=lambda e, t: observed.append(e),
                expected_session="ses_abc")
        self.assertEqual(observed, [])

    def test_valid_resumed_event_observed_before_later_divergence(self):
        observed = []
        data = (json.dumps(event()) + "\n" + json.dumps(event(session="ses_wrong")) + "\n").encode()
        with self.assertRaises(ValueError):
            flow.session_id_from_events(
                io.BytesIO(data), observer=lambda e: observed.append("ordinary"),
                timestamped_observer=lambda e, t: observed.append("timestamped"),
                expected_session="ses_abc")
        self.assertEqual(observed, ["ordinary", "timestamped"])
