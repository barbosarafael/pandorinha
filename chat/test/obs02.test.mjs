import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { createExecution } from "../lib/execution.mjs";
import { executionMarkdown } from "../components/execution-export.mjs";
import { ExecutionCard } from "../components/execution-card.mjs";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { validateCard } from "../lib/execution-store.mjs";
import { observation as normalize } from "../lib/observation.mjs";

const input = { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title: "Teste", approved: true, kind: "implementacao" };
const tick = () => new Promise((resolve) => setImmediate(resolve));
const activity = "50f2d2ed-6f4f-44b3-8326-b0d577d8d8fd";
const observation = { tipo: "observacao", versao: 1, atividade: "shell", estado: "concluida", execucao_id: null, atividade_id: activity, recebido_em: "2026-12-03T12:00:00Z", rodada: 0 };
const line = (event) => `PANDORINHA_EVENT ${JSON.stringify(event)}\n`;

function harness(store) {
  const children = [];
  const execution = createExecution({
    store,
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    readResult: async () => ({ status: "sucesso", etapa: "CI" }),
    spawn: () => {
      const child = new EventEmitter();
      child.stdout = new PassThrough();
      child.stderr = new PassThrough();
      children.push(child);
      return child;
    },
  });
  return { execution, children };
}

test("integra observações com ordem, identidade, nulos e isolamento", async () => {
  const records = new Map();
  const store = { save: async (s, c) => records.set(s, structuredClone(c)), load: async (s) => records.get(s) ?? null };
  const { execution, children } = harness(store);
  await execution.start("a", input);
  const child = children[0];
  child.stdout.write(line({ etapa: "execução", estado: "iniciada" }));
  const raw = line({ ...observation, segredo: "NÃO COPIAR" });
  child.stdout.write(raw.slice(0, 50));
  child.stdout.write(raw.slice(50));
  child.stdout.write(line({ ...observation, rodada: 1 }));
  child.stdout.write(line({ ...observation, atividade_id: null, rodada: null, recebido_em: null }));
  child.stdout.write(line({ ...observation, execucao_id: "12345678-1234-4123-8123-123456789abc" }));
  const card = execution.get("a");
  assert.deepEqual(card.events, [{ etapa: "execução", estado: "iniciada" }, observation, { ...observation, atividade_id: null, rodada: null, recebido_em: null }]);
  assert.equal(await execution.get("b"), null);
  child.emit("close", 0);
  await tick();
  await tick();
  const restored = await harness(store).execution.get("a");
  assert.deepEqual(restored.events, card.events);
  assert.doesNotMatch(JSON.stringify(restored), /NÃO COPIAR/);
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: { ...restored, running: true } }));
  assert.match(html, /Etapa atual: execução/);
  assert.match(html, /shell/);
  const markdown = executionMarkdown(restored);
  assert.match(markdown, /shell/);
  assert.match(markdown, /2026-12-03T12:00:00Z/);
});

test("gravação lenta coalesce atualizações e persiste resultado final", async () => {
  let unblock, entered;
  const blocked = new Promise((resolve) => { unblock = resolve; });
  const waiting = new Promise((resolve) => { entered = resolve; });
  let writes = 0;
  let saved;
  const store = {
    load: async () => saved ?? null,
    save: async (_session, card) => {
      writes++;
      if (writes === 2) { entered(); await blocked; }
      saved = structuredClone(card);
    },
  };
  const { execution, children } = harness(store);
  await execution.start("a", input);
  children[0].stdout.write(line({ etapa: "execução", estado: "iniciada" }));
  await waiting;
  for (let i = 0; i < 300; i++) children[0].stdout.write(line({ ...observation, atividade_id: null }));
  children[0].emit("close", 0);
  await tick();
  unblock();
  for (let i = 0; i < 5; i++) await tick();
  assert.ok(writes <= 3, `gravações: ${writes}`);
  assert.equal(saved.running, false);
  assert.equal(saved.result.status, "sucesso");
  assert.equal(saved.events.length, 301);
});

test("valida contrato OBS01, campos livres, agentes e cartões legados", () => {
  const subagent = { ...observation, atividade: "subagent", estado: "chamada_concluida", agente: "planner", rodada: 2 };
  assert.deepEqual(normalize({ ...subagent, segredo: "privado" }), subagent);
  for (const bad of [
    { ...subagent, agente: "segredo" }, { ...observation, versao: 2 },
    { ...observation, atividade_id: "segredo" }, { ...observation, rodada: -1 },
    { ...observation, recebido_em: "segredo" }, { ...observation, estado: "falhou" },
  ]) assert.equal(normalize(bad), null);
  const id = "12345678-1234-4123-8123-123456789abc";
  const legacy = { id, running: true, events: [{ etapa: "execução", estado: "iniciada" }], result: null, elapsedMs: 0 };
  assert.deepEqual(validateCard(legacy), legacy);
  assert.deepEqual(validateCard({ ...legacy, events: [subagent], truncated: true }).events, [subagent]);
  assert.throws(() => validateCard({ ...legacy, events: [{ ...observation, execucao_id: "a5da0458-d485-48fe-92d0-49c83087120e" }] }), /corrompido/);
});

test("limite de eventos, aviso e linha excessiva não impedem resultado", async () => {
  const { execution, children } = harness();
  await execution.start("a", input);
  const child = children[0];
  child.stdout.write(`PANDORINHA_EVENT ${"x".repeat(5000)}\n`);
  const message = line({ ...observation, atividade_id: null });
  child.stdout.write(message.repeat(10001));
  child.emit("close", 0);
  await tick();
  const card = execution.get("a");
  assert.equal(card.events.length, 10000);
  assert.equal(card.truncated, true);
  assert.equal(card.result.status, "sucesso");
  assert.match(executionMarkdown(card), /Linha do tempo incompleta/);
  assert.match(renderToStaticMarkup(createElement(ExecutionCard, { execution: card })), /Linha do tempo incompleta/);
});
