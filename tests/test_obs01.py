import importlib.util
import io
import json
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "obs01_flow", Path(__file__).resolve().parents[1] / "scripts" / "run_e08.py"
)
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


class ObservationTests(unittest.TestCase):
    def test_only_known_completed_tool_is_normalized_without_payload(self):
        event = {"type": "tool_use", "sessionID": "ses_abc",
                 "part": {"type": "tool", "tool": "shell",
                          "state": {"status": "completed", "output": "SECRET"}}}
        observation = flow.normalize_observation(event)
        self.assertEqual({key: observation[key] for key in ("tipo", "versao", "atividade", "estado")},
                         {"tipo": "observacao", "versao": 1, "atividade": "shell",
                          "estado": "concluida"})
        self.assertIsNone(observation["execucao_id"])
        self.assertIsNone(observation["recebido_em"])
        self.assertIsNone(observation["rodada"])
        self.assertIsNone(observation["atividade_id"])
        event["part"]["tool"] = "SECRET"
        self.assertIsNone(flow.normalize_observation(event))

    def test_context_and_repeated_activities(self):
        event = {"type": "tool_use", "part": {"type": "tool", "tool": "shell",
                 "state": {"status": "completed", "output": "SECRET"}}}
        run_id = str(uuid.uuid4())
        first = flow.normalize_observation(event, run_id, 0, "2026-12-03T12:34:56Z")
        second = flow.normalize_observation(event, run_id, 2, "2026-12-03T12:34:57Z")
        self.assertEqual((first["execucao_id"], first["rodada"], first["recebido_em"]),
                         (run_id, 0, "2026-12-03T12:34:56Z"))
        self.assertEqual(second["rodada"], 2)
        self.assertIsNone(first["atividade_id"])
        self.assertIsNone(second["atividade_id"])
        self.assertNotIn("SECRET", json.dumps(first))

    def test_activity_id_failure_is_unknown(self):
        event = {"type": "tool_use", "sessionID": "ses_abc",
                 "part": {"type": "tool", "tool": "shell", "sessionID": "ses_abc",
                 "messageID": "msg_one", "id": "call_one",
                 "state": {"status": "completed"}}}
        with patch.object(flow.hmac, "new", side_effect=OSError):
            self.assertIsNone(flow.normalize_observation(
                event, context=flow.ObservationContext())["atividade_id"])

    def test_reader_passes_receive_timestamp_to_observer(self):
        seen = []
        data = b'{"type":"step_start","sessionID":"ses_abc"}\n'
        with patch.object(flow, "observation_timestamp", return_value="2026-12-03T12:34:56Z"):
            self.assertEqual(flow.session_id_from_events(
                io.BytesIO(data), timestamped_observer=lambda event, timestamp: seen.append(timestamp)),
                "ses_abc")
        self.assertEqual(seen, ["2026-12-03T12:34:56Z"])

    def test_run_opencode_delivers_context_and_timestamp_through_queue(self):
        run_id = str(uuid.uuid4())
        emitter = object.__new__(flow.ObservationEmitter)
        emitter.events = flow.queue.Queue(maxsize=4)
        event = {"type": "tool_use", "sessionID": "ses_abc",
                 "part": {"type": "tool", "tool": "shell", "sessionID": "ses_abc",
                          "messageID": "msg_one", "id": "call_one",
                          "state": {"status": "completed", "output": "SECRET"}}}
        second_event = json.loads(json.dumps(event))
        second_event["part"]["id"] = "call_two"
        data = (json.dumps(event) + "\n" + json.dumps(second_event) + "\n").encode()
        with patch.object(flow, "observation_emitter", return_value=emitter), \
             patch.object(flow, "observation_timestamp", return_value="2026-12-03T12:34:56Z"), \
             patch.object(flow, "verify_session") as verify, \
             patch.object(flow.subprocess, "Popen") as popen:
            popen.return_value.stdout = io.BytesIO(data)
            popen.return_value.wait.return_value = 0
            self.assertEqual(flow.run_opencode("/workspace", "prompt", "ses_abc", run_id, 1,
                                               flow.ObservationContext(), model="openai/x"),
                             ("ses_abc", 0))
        verify.assert_called_once_with("/workspace", "ses_abc", run_id, 1)
        first, second = (json.loads(emitter.events.get_nowait().decode().split(" ", 1)[1])
                         for _ in range(2))
        self.assertEqual((first["execucao_id"], first["rodada"], first["recebido_em"]),
                         (run_id, 1, "2026-12-03T12:34:56Z"))
        self.assertNotEqual(first["atividade_id"], second["atividade_id"])
        self.assertNotIn("SECRET", json.dumps(first))

    def test_timestamp_failure_does_not_interrupt_session(self):
        with patch.object(flow, "datetime") as clock:
            clock.now.side_effect = OSError()
            self.assertIsNone(flow.observation_timestamp())
            seen = []
            self.assertEqual(flow.session_id_from_events(
                io.BytesIO(b'{"type":"step_start","sessionID":"ses_abc"}\n'),
                timestamped_observer=lambda event, timestamp: seen.append(timestamp)), "ses_abc")
            self.assertEqual(seen, [None])

    def test_observer_failure_does_not_change_session_validation(self):
        data = json.dumps({"type": "step_start", "sessionID": "ses_abc"}).encode() + b"\n"
        def broken(_event):
            raise RuntimeError("SECRET")
        self.assertEqual(flow.session_id_from_events(io.BytesIO(data), broken), "ses_abc")

    def test_mismatched_session_is_not_observed_and_remains_invalid(self):
        seen = []
        data = b'{"type":"step_start","sessionID":"ses_abc"}\n' + \
               b'{"type":"step_start","sessionID":"ses_other"}\n'
        with self.assertRaises(ValueError):
            flow.session_id_from_events(io.BytesIO(data), seen.append)
        self.assertEqual(len(seen), 1)

    def test_subagent_call_is_not_agent_completion_or_review_verdict(self):
        event = {"type": "tool_use", "part": {"type": "tool", "tool": "subagent",
                 "state": {"status": "completed", "input": {
                     "agent": "code-reviewer", "prompt": "SECRET"}}}}
        observation = flow.normalize_observation(event)
        self.assertEqual(observation["estado"], "chamada_concluida")
        self.assertEqual(observation["agente"], "code-reviewer")
        self.assertNotIn("SECRET", json.dumps(observation))

    def test_unknown_or_incomplete_events_are_ignored(self):
        for event in (None, {}, {"type": "text", "text": "SECRET"},
                      {"type": "tool_use", "part": {"type": "tool", "tool": "shell",
                       "state": {"status": "error"}}}):
            self.assertIsNone(flow.normalize_observation(event))

    def test_full_queue_discards_without_blocking(self):
        emitter = object.__new__(flow.ObservationEmitter)
        emitter.events = flow.queue.Queue(maxsize=1)
        emitter.events.put_nowait(b"already full")
        emitter({"type": "tool_use", "part": {"type": "tool", "tool": "shell",
                 "state": {"status": "completed"}}})
        self.assertEqual(emitter.events.qsize(), 1)

    def test_emitter_initialization_failure_is_nonfatal(self):
        with patch.dict(flow.os.environ, {"PANDORINHA_CHAT_EVENTS": "1"}), \
             patch.object(flow, "_observation_emitter", None), \
             patch.object(flow, "ObservationEmitter", side_effect=OSError):
            self.assertIsNone(flow.observation_emitter())


if __name__ == "__main__":
    unittest.main()
