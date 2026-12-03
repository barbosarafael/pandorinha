import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { createExecution } from "../lib/execution.mjs";
import { validateCard } from "../lib/execution-store.mjs";
import { ExecutionCard } from "../components/execution-card.mjs";
import { executionMarkdown } from "../components/execution-export.mjs";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

test("progresso posterior ao limite substitui observação e mantém resumo", async () => {
  let child;
  const execution = createExecution({
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    spawn: () => {
      child = new EventEmitter();
      child.stdout = new PassThrough();
      child.stderr = new PassThrough();
      return child;
    },
  });
  await execution.start("s", { demand: "teste", title: "Teste", approved: true, kind: "implementacao" });
  const line = (value) => `PANDORINHA_EVENT ${JSON.stringify(value)}\n`;
  const obs = { tipo: "observacao", versao: 1, atividade: "shell", estado: "concluida", execucao_id: null, atividade_id: null, recebido_em: "2026-12-03T12:00:00Z", rodada: 0 };
  child.stdout.write(line(obs).repeat(10001));
  child.stdout.write(line({ etapa: "CI", estado: "iniciada" }));
  const card = execution.get("s");
  assert.equal(card.events.length, 10000);
  assert.equal(card.events.at(-1).etapa, "CI");
  assert.equal(card.truncated, true);
  assert.equal(card.summary.lastProgress.etapa, "CI");
  assert.equal(card.summary.lastObservationAt, obs.recebido_em);
});

test("histórico truncado com resumo inválido não comprova etapa atual", () => {
  const card = validateCard({ id: "12345678-1234-4123-8123-123456789abc", running: true,
    events: [{ etapa: "execução", estado: "iniciada" }], truncated: true,
    summary: { lastProgress: { etapa: "execução", estado: "iniciada" }, transitions: { inesperado: {} }, failures: {}, lastObservationAt: null },
    result: null, elapsedMs: 2000 });
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: card }));
  assert.doesNotMatch(html, /Etapa atual: execução/);
  assert.match(html, /não confirmad/i);
});

test("cartão e exportação apresentam título, agentes, falhas, correções e publicação sem inventar sucesso", () => {
  const card = { id: "12345678-1234-4123-8123-123456789abc", title: "Mudança segura", running: false,
    elapsedMs: 62000, result: { status: "falha", etapa: "CI", motivo: "A etapa não foi concluída.", pr: "https://github.com/barbosarafael/pandorinha/pull/42" },
    events: [{ etapa: "execução", estado: "falhou" }, { etapa: "correção", estado: "iniciada", rodada: 1 },
      { tipo: "observacao", versao: 1, atividade: "subagent", estado: "chamada_concluida", agente: "planner", execucao_id: null, atividade_id: null, recebido_em: null, rodada: 1 },
      { etapa: "CI", estado: "falhou" }] };
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: card }));
  const md = executionMarkdown(card);
  assert.match(html, /Mudança segura/);
  assert.match(html, /planner/);
  assert.match(html, /chamada concluída/i);
  assert.match(html, /rodada 1/i);
  assert.match(html, /PR #42/);
  assert.match(md, /Mudança segura/);
  assert.match(md, /execução: falhou/);
  assert.match(md, /planner/);
});
