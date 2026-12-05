import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createExecution, EXECUTION_LIMIT_MS } from "../lib/execution.mjs";
import { validateCard } from "../lib/execution-store.mjs";
import { DECISION, DECISION_REASON, QUESTION_LIMIT, sanitizeQuestion } from "../lib/decision.mjs";
import { ExecutionCard } from "../components/execution-card.mjs";
import { canExportExecution, executionMarkdown } from "../components/execution-export.mjs";

const flush = () => new Promise((resolve) => setImmediate(resolve));
const input = { resultado: "R", fora_escopo: "F", criterios: "C", title: "Teste", approved: true, kind: "implementacao" };
const pr = "https://github.com/barbosarafael/pandorinha/pull/80";
const question = "Execuções antigas não têm duração. Deixo a coluna vazia?";
const raw = { status: DECISION, etapa: "implementação", pergunta: question, rodadas_correcao: 1, pr, branch: "x", falhas: [] };

function run(result) {
  const timers = [];
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  child.kill = () => true;
  const execution = createExecution({
    spawn: () => child,
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    readResult: async () => result,
    setTimer: (fn, ms) => { const t = { fn, ms }; timers.push(t); return t; },
    clearTimer: () => {},
  });
  return { execution, child, timers };
}

test("sanitização remove controles e bidi, exige texto e respeita o limite", () => {
  assert.equal(sanitizeQuestion(" Coluna\x00 vazia\u202e?\r\nSim\u2066 ou não\x9b? "), "Coluna vazia?\nSim ou não?");
  for (const value of [undefined, 1, "", " \n", "\u202e\x00", "x".repeat(QUESTION_LIMIT + 1)]) assert.equal(sanitizeQuestion(value), null);
  assert.equal(sanitizeQuestion("x".repeat(QUESTION_LIMIT)).length, QUESTION_LIMIT);
  assert.equal(sanitizeQuestion("a\u200e\u200f\u061c\u2028\u2029\ufeffb"), "ab");
  // Mesmo limite do host em code points: emoji (fora do BMP) conta como um.
  assert.equal([...sanitizeQuestion("😀".repeat(QUESTION_LIMIT))].length, QUESTION_LIMIT);
  assert.equal(sanitizeQuestion("😀".repeat(QUESTION_LIMIT + 1)), null);
});

test("decisão necessária sobrevive à saída com erro e traz pergunta, motivo fixo e PR", async () => {
  const h = run(raw);
  await h.execution.start("s", input);
  h.child.emit("close", 1);
  await flush();
  assert.deepEqual(h.execution.get("s").result,
    { status: DECISION, etapa: "implementação", motivo: DECISION_REASON, pergunta: question, rodadas_correcao: 1, pr });
});

test("pergunta inválida não vira decisão; pergunta em outro status é descartada", async () => {
  const invalid = run({ ...raw, pergunta: "x".repeat(QUESTION_LIMIT + 1) });
  await invalid.execution.start("s", input);
  invalid.child.emit("close", 1);
  await flush();
  assert.equal(invalid.execution.get("s").result.status, "falha");
  assert.equal(invalid.execution.get("s").result.pergunta, undefined);
  const other = run({ status: "falha", etapa: "testes", pergunta: "SEGREDO" });
  await other.execution.start("s", input);
  other.child.emit("close", 1);
  await flush();
  assert.equal(other.execution.get("s").result.pergunta, undefined);
});

test("limite de segurança prevalece e descarta a pergunta", async () => {
  const h = run(raw);
  await h.execution.start("s", input);
  h.timers.find((t) => t.ms === EXECUTION_LIMIT_MS).fn();
  h.child.emit("close", 1);
  await flush();
  const { result } = h.execution.get("s");
  assert.equal(result.status, "falha");
  assert.equal(result.pergunta, undefined);
  assert.equal(validateCard(h.execution.get("s")).result.status, "falha");
});

test("cartão persistido mantém decisão e rejeita pergunta inválida ou fora do status", () => {
  const card = { id: "12345678-1234-1234-1234-123456789abc", running: false, events: [], elapsedMs: 0,
    result: { status: DECISION, etapa: "revisão", motivo: DECISION_REASON, pergunta: question, rodadas_correcao: 0, pr } };
  assert.deepEqual(validateCard(card).result, card.result);
  for (const result of [
    { ...card.result, pergunta: undefined },
    { ...card.result, pergunta: "x".repeat(QUESTION_LIMIT + 1) },
    { ...card.result, pergunta: "com\u202ebidi" },
    { ...card.result, motivo: "Processo concluído." },
    { ...card.result, etapa: "CI" },
    { status: "falha", etapa: "testes", motivo: "A etapa não foi concluída.", pergunta: question },
  ]) assert.throws(() => validateCard({ ...card, result }), /corrompido/);
});

test("cartão exibe decisão em âmbar e a pergunta como texto puro", () => {
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: {
    id: "12345678-1234-4123-8123-123456789abc", running: false, elapsedMs: 0, events: [],
    result: { status: DECISION, etapa: "testes", motivo: DECISION_REASON, pergunta: "<script>alert(1)</script> **x**", pr } } }));
  assert.match(html, /bg-amber-400\/15[^"]*">Execução decisão necessária/);
  assert.match(html, /whitespace-pre-wrap[^>]*>Pergunta: &lt;script&gt;alert\(1\)&lt;\/script&gt; \*\*x\*\*/);
  assert.doesNotMatch(html, /<script>|<strong>/);
  assert.match(html, /PR não está pronto/);
});

test("exportação aceita a decisão e inclui a pergunta sanitizada", () => {
  const execution = { id: "12345678-1234-4123-8123-123456789abc", running: false, elapsedMs: 0, events: [],
    result: { status: DECISION, etapa: "testes", motivo: DECISION_REASON, pergunta: `${question}\nSegunda linha`, rodadas_correcao: 0 } };
  assert.equal(canExportExecution(execution), true);
  const text = executionMarkdown(execution);
  assert.match(text, /Status: decisão necessária/);
  assert.match(text, /Pergunta: Execuções antigas[^\n]*\n {2}Segunda linha/);
  assert.doesNotMatch(executionMarkdown({ ...execution, result: { ...execution.result, status: "falha", pergunta: "SEGREDO" } }), /SEGREDO/);
});
