"""E3-T5: consumo de tokens por chamada ao OpenCode, emitido como evento do host."""
import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from test_e1t2a_opencode_timeout import DockerCalls, FakeProcess
from test_e1t2b_termination import flow
from test_e1t3_failure_classification import SUCCESS
from test_e3t2_review import OK, run_review_flow

SESSION = "ses_abc123"
ATTRIBUTION = {"papel": "desenvolvedor", "task": "T1", "rodada": None}


def finish(part_id, tokens=None, session=SESSION, cost=0, **part):
    part = {"id": part_id, "sessionID": session, "type": "step-finish", "cost": cost, **part}
    if tokens is not None:
        part["tokens"] = tokens
    return json.dumps({"type": "step_finish", "sessionID": session, "part": part}).encode() + b"\n"


def tokens(input=10, output=5, reasoning=0, read=0, write=0):
    return {"input": input, "output": output, "reasoning": reasoning, "cache": {"read": read, "write": write}}


START = json.dumps({"type": "step_start", "sessionID": SESSION}).encode() + b"\n"


def run(output, consumo=ATTRIBUTION, context=None, session=None, env="1", exits=True, timeout=5,
        model="openai/gpt-6-sol#low", verify=None):
    """run_opencode com cliente falso; devolve (retorno, exceção, linhas de consumo)."""
    created = []

    def popen(command, **kwargs):
        created.append(FakeProcess(command, output=output, exits=exits))
        return created[-1]

    out = io.StringIO()
    with patch.dict(os.environ, {"PANDORINHA_CHAT_EVENTS": env}), \
            patch.object(flow.subprocess, "Popen", popen), \
            patch.object(flow.subprocess, "run", DockerCalls()), \
            patch.object(flow, "verify_session", side_effect=verify), redirect_stdout(out):
        try:
            result, error = flow.run_opencode("/workspace", "demanda", session, "run-1", 0, context,
                                              timeout=timeout, consumo=consumo, model=model), None
        except Exception as exc:
            result, error = None, exc
    lines = [line for line in out.getvalue().splitlines() if line.startswith("PANDORINHA_EVENT ")]
    return result, error, [json.loads(line[len("PANDORINHA_EVENT "):]) for line in lines], lines


class UsageCaptureTests(unittest.TestCase):
    def test_steps_are_summed_and_attributed(self):
        stream = START + finish("prt_1", tokens(10, 5, 2, 100, 7)) + finish("prt_2", tokens(20, 6, 3, 50, 0))
        result, error, events, _ = run(stream)
        self.assertIsNone(error)
        self.assertEqual(result, (SESSION, 0))
        self.assertEqual(events, [{
            "tipo": "consumo", "versao": 1, "papel": "desenvolvedor", "modelo": "openai/gpt-6-sol#low",
            "task": "T1", "unidade": "tokens", "origem": "opencode:step_finish", "passos": 2,
            "entrada": 30, "saida": 11, "reasoning": 5, "cache_leitura": 150, "cache_escrita": 7,
            "completo": True}])

    def test_rodada_and_missing_task_are_omitted_or_kept(self):
        _, _, events, _ = run(START + finish("prt_1", tokens()),
                              consumo={"papel": "correcao", "task": None, "rodada": 2})
        self.assertEqual((events[0]["papel"], events[0]["rodada"]), ("correcao", 2))
        self.assertNotIn("task", events[0])
        _, _, events, _ = run(START + finish("prt_1", tokens()), consumo={"papel": "pm"})
        self.assertNotIn("rodada", events[0])

    def test_real_zero_is_zero_and_missing_component_is_null(self):
        zero = run(START + finish("prt_1", tokens(0, 0, 0, 0, 0)))[2][0]
        self.assertEqual([zero[k] for k in ("entrada", "saida", "reasoning", "cache_leitura", "cache_escrita")],
                         [0, 0, 0, 0, 0])
        self.assertTrue(zero["completo"])
        partial = {"input": 4, "output": 1}
        event = run(START + finish("prt_1", partial))[2][0]
        self.assertEqual((event["entrada"], event["saida"]), (4, 1))
        self.assertIsNone(event["reasoning"])
        self.assertIsNone(event["cache_leitura"])
        self.assertIsNone(event["cache_escrita"])
        self.assertFalse(event["completo"])

    def test_null_in_any_step_makes_the_component_null_and_call_incomplete(self):
        stream = START + finish("prt_1", tokens(10, 5)) + finish("prt_2", {"input": 3, "output": 2})
        event = run(stream)[2][0]
        self.assertEqual((event["entrada"], event["saida"], event["reasoning"]), (13, 7, None))
        self.assertFalse(event["completo"])

    def test_step_without_tokens_is_all_null_and_incomplete(self):
        event = run(START + finish("prt_1"))[2][0]
        self.assertEqual(event["passos"], 1)
        self.assertTrue(all(event[k] is None for k in ("entrada", "saida", "reasoning", "cache_leitura",
                                                       "cache_escrita")))
        self.assertFalse(event["completo"])

    def test_invalid_values_are_null_not_zero(self):
        for bad in (-1, 1.5, "7", True, None):
            event = run(START + finish("prt_1", tokens(input=bad)))[2][0]
            self.assertIsNone(event["entrada"], bad)

    def test_no_step_finish_emits_nothing(self):
        _, error, events, _ = run(START)
        self.assertIsNone(error)
        self.assertEqual(events, [])

    def test_cost_is_never_emitted(self):
        _, _, events, lines = run(START + finish("prt_1", tokens(), cost=0.42))
        self.assertNotIn("cost", events[0])
        self.assertNotIn("custo", lines[0])
        self.assertNotIn("0.42", lines[0])

    def test_silent_without_chat_events(self):
        self.assertEqual(run(START + finish("prt_1", tokens()), env="0")[2], [])

    def test_without_consumo_nothing_is_emitted(self):
        self.assertEqual(run(START + finish("prt_1", tokens()), consumo=None)[2], [])

    def test_worst_case_line_fits_chat_limit(self):
        big = 10 ** 15
        consumo = {"papel": "revisor_plano", "task": "T" * 64, "rodada": 3}
        _, _, _, lines = run(START + finish("prt_1", tokens(big, big, big, big, big)), consumo=consumo,
                             model="m" * 128)
        self.assertEqual(len(lines), 1)
        self.assertLess(len(lines[0].encode()), 4096)


class UsageDedupTests(unittest.TestCase):
    def test_repeated_step_in_one_call_counts_once(self):
        stream = START + finish("prt_1", tokens(10, 5)) + finish("prt_1", tokens(10, 5))
        event = run(stream)[2][0]
        self.assertEqual((event["passos"], event["entrada"]), (1, 10))

    def test_resumed_session_reemission_is_not_counted_twice(self):
        context = flow.ObservationContext()
        first = run(START + finish("prt_1", tokens(10, 5)), context=context)[2]
        second = run(START + finish("prt_1", tokens(10, 5)) + finish("prt_2", tokens(7, 1)),
                     context=context, session=SESSION)[2]
        self.assertEqual((first[0]["passos"], first[0]["entrada"]), (1, 10))
        self.assertEqual((second[0]["passos"], second[0]["entrada"]), (1, 7))

    def test_call_with_only_repeated_steps_emits_nothing(self):
        context = flow.ObservationContext()
        run(START + finish("prt_1", tokens()), context=context)
        self.assertEqual(run(START + finish("prt_1", tokens()), context=context, session=SESSION)[2], [])

    def test_step_from_another_session_is_not_counted(self):
        other = "ses_zzz999"
        stream = START + finish("prt_1", tokens(10, 5)) + finish("prt_9", tokens(99, 9), session=other)
        _, error, events, _ = run(stream, session=SESSION)
        self.assertIsInstance(error, ValueError)
        self.assertEqual(events[0]["entrada"], 10)


class UsageFailureTests(unittest.TestCase):
    def test_nonzero_exit_is_emitted_as_incomplete(self):
        with patch.object(FakeProcess, "poll", return_value=3):
            result, error, events, _ = run(START + finish("prt_1", tokens()))
        self.assertIsNone(error)
        self.assertEqual(result[1], 3)
        self.assertFalse(events[0]["completo"])

    def test_timeout_keeps_partial_usage_and_the_original_failure(self):
        result, error, events, _ = run(START + finish("prt_1", tokens(10, 5)), exits=False, timeout=0.2)
        self.assertEqual(error.codigo, "OPENCODE_TIMEOUT")
        self.assertEqual((events[0]["passos"], events[0]["entrada"], events[0]["completo"]), (1, 10, False))

    def test_stop_unconfirmed_still_emits_and_keeps_failure(self):
        created = []

        def popen(command, **kwargs):
            created.append(FakeProcess(command, output=START + finish("prt_1", tokens()), exits=False))
            return created[-1]

        out = io.StringIO()
        with patch.dict(os.environ, {"PANDORINHA_CHAT_EVENTS": "1"}), \
                patch.object(flow.subprocess, "Popen", popen), \
                patch.object(flow.subprocess, "run", DockerCalls("pandorinha-e08-x-run\n")), \
                redirect_stdout(out):
            with self.assertRaises(flow.HostFailure) as raised:
                flow.run_opencode("/workspace", "d", None, "run-1", 0, timeout=0.2, consumo=ATTRIBUTION,
                                  model="openai/x")
        self.assertEqual(raised.exception.codigo, "OPENCODE_STOP_UNCONFIRMED")
        self.assertIn('"completo": false', out.getvalue())

    def test_invalid_line_keeps_earlier_steps_and_the_original_error(self):
        stream = START + finish("prt_1", tokens(10, 5)) + b"nao-e-json\n"
        _, error, events, _ = run(stream)
        self.assertIsInstance(error, ValueError)
        self.assertEqual(events[0]["entrada"], 10)
        self.assertFalse(events[0]["completo"])

    def test_verify_session_failure_emits_nothing(self):
        _, error, events, _ = run(START + finish("prt_1", tokens()), session=SESSION,
                                  verify=flow.SessionMismatch("x"))
        self.assertIsInstance(error, flow.SessionMismatch)
        self.assertEqual(events, [])

    def test_emission_failure_does_not_change_the_result(self):
        with patch.object(flow, "emit_usage", side_effect=OSError("stdout fechado")):
            result, error, _, _ = run(START + finish("prt_1", tokens()))
        self.assertIsNone(error)
        self.assertEqual(result, (SESSION, 0))

    def test_print_failure_is_swallowed(self):
        real_print = print

        def failing(*args, **kwargs):
            if args and str(args[0]).startswith("PANDORINHA_EVENT"):
                raise BrokenPipeError()
            return real_print(*args, **kwargs)

        with patch("builtins.print", failing):
            result, error, _, _ = run(START + finish("prt_1", tokens()))
        self.assertIsNone(error)
        self.assertEqual(result, (SESSION, 0))

    def test_meter_construction_failure_does_not_break_the_call(self):
        class Bare:  # contexto de observação sem `usage_seen`
            pass

        result, error, events, _ = run(START + finish("prt_1", tokens()), context=Bare())
        self.assertIsNone(error)
        self.assertEqual(result, (SESSION, 0))
        self.assertEqual(events, [])

    def test_accumulator_failure_does_not_break_reading(self):
        with patch.object(flow.UsageMeter, "observe", side_effect=RuntimeError("falha")):
            result, error, events, _ = run(START + finish("prt_1", tokens()))
        self.assertIsNone(error)
        self.assertEqual(result, (SESSION, 0))
        self.assertEqual(events, [])


class UsageAttributionTests(unittest.TestCase):
    def consumos(self, harness):
        return [(c.kwargs.get("consumo") or {}) for c in harness.developer.call_args_list]

    def test_every_role_is_attributed(self):
        fail = {"status": "falha", "etapa": "testes", "motivo": "falhou"}
        _, _, _, harness = run_review_flow(self, (fail, SUCCESS), [OK])
        roles = [(c.get("papel"), c.get("task"), c.get("rodada")) for c in self.consumos(harness)]
        self.assertEqual(roles, [("pm", None, None), ("arquiteto", None, None), ("revisor_plano", None, None),
                                 ("desenvolvedor", "T1", None), ("correcao", "T1", 1),
                                 ("revisor_final", "T1", 1)])

    def test_ci_correction_has_no_task(self):
        _, _, _, harness = run_review_flow(self, (SUCCESS, SUCCESS), [OK, OK],
                                           ci=[flow.CICheckFailed("x"), None])
        correction = [c for c in self.consumos(harness) if c.get("papel") == "correcao"]
        self.assertEqual(len(correction), 1)
        self.assertIsNone(correction[0].get("task"))


if __name__ == "__main__":
    unittest.main()
