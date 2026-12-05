import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { createExecution } from "../lib/execution.mjs";
import { createExecutionStore } from "../lib/execution-store.mjs";
import { executionMarkdown } from "../components/execution-export.mjs";
import { mkdtemp, readFile, readdir, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import { tmpdir } from "node:os";

// O armazenamento é compartilhado por instâncias, como ocorre após reiniciar o servidor.
function memoryStore() {
  const records = new Map();
  return {
    load: async (session) => structuredClone(records.get(session) ?? null),
    save: async (session, card) => { records.set(session, structuredClone(card)); },
  };
}

function harness(store, result, clock = { now: 1000 }) {
  const children = [];
  const execution = createExecution({
    store,
    now: () => clock.now,
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    spawn: () => {
      const child = new EventEmitter();
      child.stdout = new PassThrough();
      child.stderr = new PassThrough();
      children.push(child);
      return child;
    },
    readResult: async () => result,
  });
  return { execution, children };
}

const input = { resultado: "Demanda privada", fora_escopo: "Nada", criterios: "Ok", title: "Teste", approved: true, kind: "implementacao" };
const tick = () => new Promise((resolve) => setImmediate(resolve));
const success = { status: "sucesso", etapa: "CI", rodadas_correcao: 2, pr: "https://github.com/barbosarafael/pandorinha/pull/42" };
const failure = { status: "falha", etapa: "CI", codigo: "CI_TIMEOUT", rodadas_correcao: 1 };

test("recupera o último cartão de cada conversa após reinício, com a demanda aprovada", async () => {
  const store = memoryStore();
  const clock = { now: 1000 };
  const first = harness(store, success, clock);
  await first.execution.start("a", input);
  const id = (await first.execution.get("a")).id;
  assert.match(id, /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/);
  first.children[0].stdout.write('PANDORINHA_EVENT {"etapa":"correção","estado":"concluída","rodada":2}\n');
  clock.now = 3500;
  first.children[0].emit("close", 0);
  await tick();
  const second = harness(store, failure, clock);
  await second.execution.start("b", input);
  clock.now = 4500;
  second.children[0].emit("close", 1);
  await tick();

  const restarted = harness(store, success, clock).execution;
  const a = await restarted.get("a");
  const b = await restarted.get("b");
  assert.equal(a.id, id);
  assert.equal(a.running, false);
  assert.equal(a.elapsedMs, 2500);
  assert.equal(a.endedAt, 3500);
  assert.equal(a.result.status, "sucesso");
  assert.equal(a.result.rodadas_correcao, 2);
  assert.equal(a.result.pr, success.pr);
  assert.deepEqual(a.events, [{ etapa: "correção", estado: "concluída", rodada: 2 }]);
  assert.equal(b.result.status, "falha");
  assert.equal(b.endedAt, 4500);
  assert.equal(b.result.rodadas_correcao, 1);
  assert.match(executionMarkdown(a), /Status: sucesso/);
  assert.match(executionMarkdown(a), /pull\/42/);
  assert.match(executionMarkdown(b), /Status: falha/);
  assert.doesNotMatch(executionMarkdown(b), /tempo limite|Demanda privada/);
  assert.match(b.result.motivo, /tempo limite/);
  assert.notEqual(a.id, b.id);
  const approved = "## Resultado esperado\nDemanda privada\n\n## Fora do escopo\nNada\n\n## Critérios de aceite\nC1. Ok";
  assert.equal(a.demand, approved);
  assert.equal(b.demand, approved);
  assert.doesNotMatch(executionMarkdown(a), /Demanda privada/);
  assert.equal(await restarted.get("ausente"), null);
});

test("reinício durante execução não confirma sucesso nem mantém execução ativa fictícia", async () => {
  const store = memoryStore();
  const first = harness(store, success);
  await first.execution.start("a", input);
  const id = (await first.execution.get("a")).id;
  await tick();
  const card = await harness(store, success).execution.get("a");
  assert.equal(card.id, id);
  assert.equal(card.running, false);
  assert.equal(card.endedAt, undefined);
  assert.notEqual(card.result?.status, "sucesso");
  assert.match(executionMarkdown(card), /Status: não confirmada/);
});

test("falha de persistência não converte falha do E08 em sucesso nem perde cartão em memória", async () => {
  let writes = 0;
  const store = { load: async () => null, save: async () => { if (++writes > 1) throw Error("disco indisponível"); } };
  const { execution, children } = harness(store, failure);
  await execution.start("a", input);
  children[0].emit("close", 1);
  await tick();
  const card = await execution.get("a");
  assert.equal(card.running, false);
  assert.equal(card.result.status, "falha");
  assert.equal(card.persistenceError, true);
});

test("falha inicial de persistência impede spawn", async () => {
  const store = { load: async () => null, save: async () => { throw Error("disco indisponível"); } };
  const { execution, children } = harness(store, failure);
  await assert.rejects(execution.start("a", input), /disco indisponível/);
  assert.equal(children.length, 0);
});

test("última execução da mesma conversa prevalece sobre a anterior", async () => {
  const store = memoryStore();
  const first = harness(store, failure);
  await first.execution.start("a", input);
  const oldId = (await first.execution.get("a")).id;
  first.children[0].emit("close", 1);
  await tick();
  const second = harness(store, success);
  await second.execution.start("a", input);
  const newId = (await second.execution.get("a")).id;
  second.children[0].emit("close", 0);
  await tick();
  const card = await harness(store, success).execution.get("a");
  assert.notEqual(newId, oldId);
  assert.equal(card.id, newId);
  assert.equal(card.result.status, "sucesso");
});

test("reserva antes da primeira operação assíncrona", async () => {
  let release;
  const store = { load: async () => null, save: () => new Promise((resolve) => { release = resolve; }) };
  const { execution } = harness(store, success);
  const first = execution.start("a", input);
  await assert.rejects(execution.start("b", input), /andamento/);
  await tick();
  release();
  await first;
});

test("arquivo privado usa hash, serializa, valida corrupção e distingue ausência", async () => {
  const dir = await mkdtemp(path.join(tmpdir(), "execution-store-test-"));
  try {
    const store = createExecutionStore(dir);
    const card = { id: "12345678-1234-1234-1234-123456789abc", running: true, events: [], result: null, elapsedMs: 0, demand: "segredo" };
    assert.equal(await store.load("ausente"), null);
    await Promise.all([store.save("../conversa", card), store.save("../conversa", { ...card, elapsedMs: 12 })]);
    const names = await readdir(dir);
    assert.equal(names.length, 1);
    assert.match(names[0], /^[a-f0-9]{64}\.json$/);
    assert.doesNotMatch(names[0], /conversa/);
    assert.doesNotMatch(await readFile(path.join(dir, names[0]), "utf8"), /conversa/);
    assert.equal((await store.load("../conversa")).elapsedMs, 12);
    assert.equal((await store.load("../conversa")).demand, "segredo");
    await writeFile(path.join(dir, names[0]), "{");
    await assert.rejects(store.load("../conversa"), /corrompido/);
    const inaccessible = createExecutionStore(path.join(dir, names[0], "sub"));
    await assert.rejects(inaccessible.load("a"), /inacessível/);
  } finally { await rm(dir, { recursive: true, force: true }); }
});

test("gravações de jobs sucessivos da mesma sessão não permitem snapshot antigo sobrescrever o novo", async () => {
  let saved = null;
  let releaseOld;
  let oldEntered;
  const entered = new Promise((resolve) => { oldEntered = resolve; });
  const blocked = new Promise((resolve) => { releaseOld = resolve; });
  const store = {
    load: async () => structuredClone(saved),
    save: async (_session, card) => {
      const copy = structuredClone(card);
      if (!copy.running) { oldEntered(); await blocked; }
      saved = copy;
    },
  };
  const { execution, children } = harness(store, success);
  await execution.start("a", input);
  const oldId = (await execution.get("a")).id;
  children[0].emit("close", 0);
  await entered;
  const next = execution.start("a", input);
  await tick();
  releaseOld();
  await next;
  await tick();
  const latest = await harness(store, success).execution.get("a");
  assert.notEqual(latest.id, oldId);
  assert.equal(latest.id, (await execution.get("a")).id);
});

test("eventos recebidos após início de finish não alteram o cartão nem o snapshot final", async () => {
  const store = memoryStore();
  let releaseResult;
  const result = new Promise((resolve) => { releaseResult = resolve; });
  const { execution, children } = harness(store, result);
  await execution.start("a", input);
  children[0].stdout.write('PANDORINHA_EVENT {"etapa":"execução","estado":"iniciada"}\n');
  children[0].emit("close", 0);
  assert.equal((await execution.get("a")).endedAt, undefined);
  children[0].stdout.write('PANDORINHA_EVENT {"etapa":"CI","estado":"concluída"}\n');
  releaseResult(success);
  await tick();
  assert.deepEqual((await execution.get("a")).events, [{ etapa: "execução", estado: "iniciada" }]);
  assert.deepEqual((await harness(store, success).execution.get("a")).events, [{ etapa: "execução", estado: "iniciada" }]);
});

test("instante é preservado no armazenamento real e histórico não ganha data", async () => {
  const dir = await mkdtemp(path.join(tmpdir(), "execution-ended-test-"));
  try {
    const store = createExecutionStore(dir);
    const clock = { now: 1000 };
    const { execution, children } = harness(store, success, clock);
    await execution.start("a", input);
    clock.now = 123456789;
    children[0].emit("close", 0);
    await tick();
    assert.equal((await harness(store, success).execution.get("a")).endedAt, 123456789);
    const legacy = { id: "12345678-1234-1234-1234-123456789abc", running: false, events: [], result: { status: "sucesso", etapa: "CI", motivo: "Processo concluído." }, elapsedMs: 0 };
    await store.save("legacy", legacy);
    assert.equal((await store.load("legacy")).endedAt, undefined);
    for (const endedAt of [NaN, Infinity, -8640000000000001, 8640000000000001, 1.5, "0", null]) {
      assert.throws(() => store.save("bad", { ...legacy, endedAt }), /corrompido/);
    }
    assert.throws(() => store.save("bad", { ...legacy, running: true, result: null, endedAt: 0 }), /corrompido/);
  } finally { await rm(dir, { recursive: true, force: true }); }
});

test("snapshot v1 em andamento recupera estado não confirmado e tempo congelado sem inventar resultado", async () => {
  const dir = await mkdtemp(path.join(tmpdir(), "execution-v1-test-"));
  try {
    const store = createExecutionStore(dir);
    const card = { id: "12345678-1234-1234-1234-123456789abc", running: true, events: [{ etapa: "execução", estado: "iniciada" }], result: null, elapsedMs: 2500 };
    await store.save("a", card);
    const clock = { now: 100000 };
    const execution = harness(store, success, clock).execution;
    const recovered = await execution.get("a");
    assert.equal(recovered.running, false);
    assert.equal(recovered.unconfirmed, true);
    assert.equal(recovered.result, null);
    assert.equal(recovered.elapsedMs, 2500);
    clock.now += 90000;
    assert.deepEqual(await execution.get("a"), recovered);
  } finally { await rm(dir, { recursive: true, force: true }); }
});

test("rejeição de escrita intermediária não bloqueia gravações posteriores da sessão", async () => {
  let writes = 0;
  let saved;
  const store = {
    load: async () => saved ?? null,
    save: async (_session, card) => {
      writes++;
      if (writes === 2) throw Error("disco indisponível");
      saved = structuredClone(card);
    },
  };
  const { execution, children } = harness(store, success);
  await execution.start("a", input);
  children[0].stdout.write('PANDORINHA_EVENT {"etapa":"execução","estado":"iniciada"}\n');
  children[0].emit("close", 0);
  await tick();
  assert.equal(writes, 3);
  assert.equal(saved.result.status, "sucesso");
  assert.equal((await execution.get("a")).persistenceError, true);
});

test("cartão antigo sem demanda continua válido; demanda inválida é corrupção", async () => {
  const { validateCard } = await import("../lib/execution-store.mjs");
  const card = { id: "12345678-1234-1234-1234-123456789abc", running: true, events: [], result: null, elapsedMs: 0 };
  assert.equal(validateCard(card).demand, undefined);
  assert.equal(validateCard({ ...card, demand: "Aprovada" }).demand, "Aprovada");
  for (const demand of [42, null, "", "x".repeat(20001)]) assert.throws(() => validateCard({ ...card, demand }), /corrompido/);
});

test("a demanda aprovada está no primeiro registro persistido", async () => {
  const saved = [];
  const store = { save: async (_s, card) => { saved.push(structuredClone(card)); }, load: async () => null };
  const { execution } = harness(store, success);
  await execution.start("a", input);
  assert.match(saved[0].demand, /Demanda privada/);
});
