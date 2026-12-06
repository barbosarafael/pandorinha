// E3-T1: o progresso identifica a task atual sem colidir entre tasks.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createExecution } from "../lib/execution.mjs";
import { validateCard } from "../lib/execution-store.mjs";
import { emptySummary, progress, recordProgress, validateSummary } from "../lib/execution-summary.mjs";
import { ExecutionCard } from "../components/execution-card.mjs";
import { executionMarkdown } from "../components/execution-export.mjs";

test("progress aceita task só em execução/correção e com id válido", () => {
  assert.deepEqual(progress({ etapa: "execução", estado: "iniciada", task: "T2" }), { etapa: "execução", estado: "iniciada", task: "T2" });
  assert.deepEqual(progress({ etapa: "correção", estado: "falhou", rodada: 1, task: "T1" }), { etapa: "correção", estado: "falhou", rodada: 1, task: "T1" });
  assert.deepEqual(progress({ etapa: "execução", estado: "iniciada" }), { etapa: "execução", estado: "iniciada" });
  for (const bad of [{ etapa: "CI", estado: "iniciada", task: "T1" }, { etapa: "execução", estado: "iniciada", task: "T 1" },
    { etapa: "execução", estado: "iniciada", task: 1 }, { etapa: "execução", estado: "iniciada", task: "x".repeat(33) }])
    assert.equal(progress(bad), null, JSON.stringify(bad));
});

test("resumo separa as tasks e valida chaves persistidas", () => {
  const summary = emptySummary();
  for (const event of [{ etapa: "execução", estado: "concluída", task: "T1" }, { etapa: "execução", estado: "falhou", task: "T2" }])
    recordProgress(summary, progress(event));
  assert.deepEqual(Object.keys(summary.transitions), ["execução:T1", "execução:T2"]);
  assert.deepEqual(validateSummary(summary), summary);
  assert.equal(validateSummary({ ...summary, transitions: { ...summary.transitions, "execução:T9": summary.transitions["execução:T1"] } }), null);
  const many = emptySummary();
  for (const id of ["T1", "T2", "T3", "T4", "T5"]) recordProgress(many, progress({ etapa: "execução", estado: "concluída", task: id }));
  assert.equal(validateSummary(many), null);
});

test("execução ao vivo, persistência, cartão e exportação mostram a task", async () => {
  let child;
  const execution = createExecution({
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    spawn: () => { child = new EventEmitter(); child.stdout = new PassThrough(); child.stderr = new PassThrough(); return child; },
  });
  await execution.start("s", { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title: "Teste", approved: true, kind: "implementacao" });
  const line = (value) => `PANDORINHA_EVENT ${JSON.stringify(value)}\n`;
  child.stdout.write(line({ etapa: "execução", estado: "concluída", task: "T1" }) + line({ etapa: "execução", estado: "iniciada", task: "T2" })
    + line({ etapa: "execução", estado: "iniciada", task: "T 2" }));
  const card = execution.get("s");
  assert.deepEqual(card.events, [{ etapa: "execução", estado: "concluída", task: "T1" }, { etapa: "execução", estado: "iniciada", task: "T2" }]);
  const restored = validateCard({ ...card, id: "12345678-1234-1234-1234-123456789abc" });
  assert.deepEqual(restored.events, card.events);
  assert.throws(() => validateCard({ ...card, id: "12345678-1234-1234-1234-123456789abc", events: [{ etapa: "CI", estado: "iniciada", task: "T1" }] }), /corrompido/);
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: card }));
  assert.match(html, /Etapa atual: execução — T2/);
  assert.match(html, /execução — T1: /);
  assert.match(executionMarkdown({ ...card, running: false, result: { status: "falha" } }), /- execução — T2: iniciada/);
});
