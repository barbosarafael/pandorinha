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
import { ObservationDedup } from "../lib/observation.mjs";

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
  await execution.start("s", { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title: "Teste", approved: true, kind: "implementacao" });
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

test("resumo inconsistente não afirma progresso corrente e não invalida histórico", () => {
  const card = validateCard({ id: "12345678-1234-4123-8123-123456789abc", running: true, elapsedMs: 0, result: null,
    events: [{ etapa: "execução", estado: "iniciada" }],
    summary: { lastProgress: { etapa: "execução", estado: "iniciada" }, transitions: { execução: { etapa: "execução", estado: "concluída" } }, failures: {}, lastObservationAt: null } });
  assert.equal(card.summary, undefined);
  assert.equal(card.summaryUnconfirmed, true);
  assert.equal(card.events.length, 1);
});

test("resumo explícito sem progresso não promove evento antigo a etapa atual", () => {
  const card = { running: true, elapsedMs: 0, result: null, events: [{ etapa: "execução", estado: "iniciada" }],
    summary: { lastProgress: null, transitions: {}, failures: {}, lastObservationAt: null } };
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: card }));
  assert.doesNotMatch(html, /Etapa atual: execução/);
  assert.match(html, /Etapa atual não confirmada/);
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

test("shell consecutivo é agrupado e concluídas são recolhíveis sem esconder falhas", () => {
  const obs = { tipo: "observacao", versao: 1, atividade: "shell", estado: "concluida", execucao_id: null, atividade_id: null, recebido_em: null, rodada: 0 };
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: { running: true, elapsedMs: 1000, result: null,
    events: [{ etapa: "preparação", estado: "concluída" }, obs, obs, { etapa: "execução", estado: "falhou" }] } }));
  assert.match(html, /<details/);
  assert.match(html, /2 chamadas shell/);
  assert.match(html, /falhou/);
});

test("idade da observação usa somente recebido_em válido e não aceita futuro", () => {
  const render = (timestamp, now) => renderToStaticMarkup(createElement(ExecutionCard, { now, execution: {
    running: true, elapsedMs: 0, result: null, events: [], summary: { lastObservationAt: timestamp, lastProgress: null } } }));
  assert.match(render("2026-12-03T12:00:00Z", Date.parse("2026-12-03T12:00:30Z")), /Última observação recebida há 30s/);
  assert.match(render("2026-12-03T12:00:00Z", Date.parse("2026-12-03T11:59:00Z")), /Última observação: desconhecida/);
  assert.match(render(null, Date.parse("2026-12-03T12:00:30Z")), /Última observação: desconhecida/);
});

test("timestamp nulo da última observação não reaproveita registro anterior", () => {
  const old = { tipo: "observacao", versao: 1, atividade: "shell", estado: "concluida", execucao_id: null, atividade_id: null, recebido_em: "2026-12-03T12:00:00Z", rodada: 0 };
  const html = renderToStaticMarkup(createElement(ExecutionCard, { now: Date.parse("2026-12-03T12:00:30Z"),
    execution: { running: true, elapsedMs: 0, result: null, events: [old],
      summary: { lastObservationAt: null, lastProgress: null } } }));
  assert.match(html, /Última observação: desconhecida/);
  assert.doesNotMatch(html, /recebida há/);
});

test("histórico sem resumo não comprova horário da última observação recebida", () => {
  const obs = { tipo: "observacao", versao: 1, atividade: "shell", estado: "concluida", execucao_id: null, atividade_id: null, recebido_em: "2026-12-03T12:00:00Z", rodada: 0 };
  const html = renderToStaticMarkup(createElement(ExecutionCard, { now: Date.parse("2026-12-03T12:00:30Z"),
    execution: { running: false, unconfirmed: true, elapsedMs: 0, result: null, events: [obs] } }));
  assert.match(html, /Última observação: desconhecida/);
});

test("saída com erro impede confirmação de sucesso", async () => {
  let child;
  const execution = createExecution({
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    readResult: async () => ({ status: "sucesso", etapa: "CI" }),
    spawn: () => { child = new EventEmitter(); child.stdout = new PassThrough(); child.stderr = new PassThrough(); return child; },
  });
  await execution.start("s", { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title: "Teste", approved: true, kind: "implementacao" });
  child.emit("close", 1);
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(execution.get("s").result.status, "falha");
});

test("publicação e CI não observados aparecem na linha do tempo sem contador isolado", () => {
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: { running: true, elapsedMs: 0, result: null, events: [] } }));
  assert.match(html, /Publicação.*não observada/i);
  assert.match(html, /CI.*não observado/i);
  assert.doesNotMatch(html, /Correções:/);
});

test("etapas concluídas consecutivas são recolhidas conjuntamente sem ocultar falha", () => {
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: { running: false, elapsedMs: 0, result: null,
    events: [{ etapa: "preparação", estado: "concluída" }, { etapa: "execução", estado: "concluída" }, { etapa: "CI", estado: "falhou" }] } }));
  assert.match(html, /2 registros de progresso e chamadas/);
  assert.match(html, /<\/details>.*CI.*falhou/);
});

test("chamadas agrupadas não afirmam conclusão de etapas ou agentes", () => {
  const agent = { tipo: "observacao", atividade: "subagent", agente: "planner", rodada: null, recebido_em: null };
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: { running: true, elapsedMs: 0, result: null, events: [agent, agent] } }));
  assert.match(html, /2 registros de progresso e chamadas/);
  assert.doesNotMatch(html, /etapas concluídas/i);
});

test("publicação e CI removidos da cronologia aparecem como evidência no resumo", () => {
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: { running: false, elapsedMs: 0, result: null, events: [], truncated: true,
    summary: { lastProgress: null, transitions: { publicação: { etapa: "publicação", estado: "concluída" }, CI: { etapa: "CI", estado: "falhou" } }, failures: {} } } }));
  assert.match(html, /publicação.*concluída.*resumo/i);
  assert.match(html, /CI.*falhou.*resumo/i);
});

test("falha preservada no resumo é visível quando removida da timeline", () => {
  const card = { running: false, elapsedMs: 0, events: [], truncated: true,
    summary: { lastProgress: { etapa: "CI", estado: "concluída" }, transitions: {}, failures: { execução: { etapa: "execução", estado: "falhou" } }, lastObservationAt: null },
    result: { status: "sucesso", etapa: "CI", motivo: "Processo concluído." } };
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: card }));
  assert.match(html, /execução.*falhou/);
  assert.match(executionMarkdown(card), /execução.*falhou/);
});

test("duplicatas atualizam timestamp e resumo sobrevive à persistência e recuperação", async () => {
  let child, saved;
  const store = { save: async (_session, card) => { saved = structuredClone(card); }, load: async () => saved };
  const options = { store, prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    spawn: () => { child = new EventEmitter(); child.stdout = new PassThrough(); child.stderr = new PassThrough(); return child; } };
  const execution = createExecution(options);
  await execution.start("s", { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title: "Teste", approved: true, kind: "implementacao" });
  const line = (value) => `PANDORINHA_EVENT ${JSON.stringify(value)}\n`;
  const obs = { tipo: "observacao", versao: 1, atividade: "shell", estado: "concluida", execucao_id: null, atividade_id: "50f2d2ed-6f4f-44b3-8326-b0d577d8d8fd", recebido_em: "2026-12-03T12:00:00Z", rodada: 0 };
  child.stdout.write(line({ etapa: "execução", estado: "falhou" }));
  child.stdout.write(line({ etapa: "correção", estado: "iniciada", rodada: 2 }));
  child.stdout.write(line(obs));
  child.stdout.write(line({ ...obs, recebido_em: null }));
  for (let i = 0; i < 3; i++) await new Promise((resolve) => setImmediate(resolve));
  assert.equal(saved.events.length, 3);
  assert.equal(saved.summary.lastObservationAt, null);
  assert.equal(saved.summary.failures["execução"].estado, "falhou");
  const restored = await createExecution(options).get("s");
  assert.equal(restored.unconfirmed, true);
  assert.equal(restored.title, "Teste");
  assert.equal(restored.summary.lastProgress.rodada, 2);
});

test("progresso substitui oficial mais antigo quando não há observações", async () => {
  let child;
  const execution = createExecution({ prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    spawn: () => { child = new EventEmitter(); child.stdout = new PassThrough(); child.stderr = new PassThrough(); return child; } });
  await execution.start("s", { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title: "Teste", approved: true, kind: "implementacao" });
  const line = (value) => `PANDORINHA_EVENT ${JSON.stringify(value)}\n`;
  child.stdout.write(line({ etapa: "execução", estado: "falhou" }).repeat(10000));
  child.stdout.write(line({ etapa: "CI", estado: "iniciada" }));
  const card = execution.get("s");
  assert.equal(card.events.length, 10000);
  assert.equal(card.events.at(-1).etapa, "CI");
  assert.equal(card.summary.failures["execução"].estado, "falhou");
});

test("deduplicação FIFO limita 10000 identidades e esquece a mais antiga", () => {
  const seen = new ObservationDedup();
  for (let i = 0; i < 10000; i++) assert.equal(seen.add(`id-${i}`), true);
  assert.equal(seen.add("id-0"), false);
  assert.equal(seen.add("id-10000"), true);
  assert.equal(seen.add("id-0"), true);
  assert.equal(seen.add("id-9999"), false);
  assert.equal(seen.size, 10000);
});
