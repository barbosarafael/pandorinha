// E4-T1: Chat real (createExecution + store em disco) iniciando o host real (main() do run_e08.py) por
// tests/e4t1_driver.py, que troca só Docker/OpenCode/rede/gh por fakes. Os eventos PANDORINHA_EVENT
// atravessam o canal verdadeiro até o cartão persistido. Sem provedor, Docker ou GitHub reais.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn as spawnProcess } from "node:child_process";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createExecution } from "../lib/execution.mjs";
import { createExecutionStore } from "../lib/execution-store.mjs";
import { deriveTasks } from "../lib/task-status.mjs";
import { deriveConsumo } from "../lib/consumo.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const driver = path.join(root, "tests/e4t1_driver.py");
const input = { resultado: "R", fora_escopo: "F", criterios: "exporta CSV\nbotão visível", title: "Teste", approved: true, kind: "implementacao" };
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function run(t, script, overrides = {}) {
  const dir = await mkdtemp(path.join(tmpdir(), "e4t1-chat-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  await writeFile(path.join(dir, "script.json"), JSON.stringify(script));
  const state = path.join(dir, "state");
  await import("node:fs/promises").then((fs) => fs.mkdir(state));
  let spawned = 0;
  const store = createExecutionStore(path.join(dir, "store"));
  const make = () => createExecution({
    root, store,
    spawn: (_command, args, options) => {
      spawned += 1;
      return spawnProcess("python3", [driver, ...args.slice(1)], { ...options,
        env: { ...options.env, HOME: dir, TMPDIR: dir, E4T1_STATE: state, E4T1_SCRIPT: path.join(dir, "script.json") } });
    },
  });
  const execution = make();
  await execution.start("sessao", { ...input, ...overrides });
  let card;
  for (let i = 0; i < 600; i++) {
    card = await store.load("sessao").catch(() => null);
    if (card && !card.running && card.result) break;
    await sleep(100);
  }
  assert.ok(card && !card.running && card.result, "a execução deveria terminar");
  const { readFile } = await import("node:fs/promises");
  const read = async (name) => (await readFile(path.join(state, name), "utf8").catch(() => "")).split("\n").filter(Boolean);
  const calls = (await read("calls.jsonl")).map((line) => JSON.parse(line));
  const published = await read("publish.log");
  // Reexibir após o término (recarga/reinício): mesmo cartão e nenhum novo processo.
  const before = spawned;
  const reopened = await make().get("sessao");
  assert.equal(spawned, before, "reexibir o cartão não pode iniciar nova execução");
  assert.deepEqual(reopened.result, card.result);
  assert.equal(reopened.events.length, card.events.length);
  return { card, calls, published, spawned: () => spawned, roles: calls.map((c) => [c.papel, c.task]) };
}

const failedEvents = (card, etapa) => card.events.filter((e) => e.etapa === etapa && e.estado === "falhou");

test("demanda sem aprovação não inicia o host nem cria cartão", async (t) => {
  let spawned = 0;
  const dir = await mkdtemp(path.join(tmpdir(), "e4t1-chat-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const store = createExecutionStore(dir);
  const execution = createExecution({ root, store, spawn: () => { spawned += 1; throw new Error("não deve iniciar"); } });
  for (const approved of [false, undefined, "true"]) {
    await assert.rejects(() => execution.start("sessao", { ...input, approved }), /aprovação explícita/);
  }
  assert.equal(spawned, 0);
  assert.equal(await store.load("sessao"), null);
  assert.equal(await execution.get("sessao"), null);
});

test("uma task aprovada chega ao cartão com Tasks, Consumo e PR único", async (t) => {
  const { card, published, roles } = await run(t, { tasks: ["T1"] });
  assert.equal(card.result.status, "sucesso");
  assert.match(card.result.pr, /\/pull\/1$/);
  assert.equal(published.length, 1);
  assert.deepEqual(roles.filter(([papel]) => papel === "desenvolvedor"), [["desenvolvedor", "T1"]]);
  const tasks = deriveTasks(card.events, card.result);
  assert.deepEqual(tasks.tasks.map((x) => [x.id, x.estado, x.correcoes]), [["T1", "concluída", 0]]);
  assert.deepEqual(deriveConsumo(card.events).groups.map((g) => g.papel),
    ["pm", "arquiteto", "revisor_plano", "desenvolvedor", "revisor_final"]);
});

test("plano inválido falha no planejamento sem chamar o desenvolvedor nem publicar", async (t) => {
  const { card, roles, published } = await run(t, { tasks: ["T1", "T2"], pm: "invalido" });
  assert.deepEqual(roles, [["pm", null]]);
  assert.deepEqual([card.result.status, card.result.etapa], ["falha", "planejamento"]);
  assert.deepEqual(published, []);
  assert.equal(deriveTasks(card.events, card.result), null);
});

test("correção aprovada aparece como correção da task e termina em sucesso", async (t) => {
  const { card, published } = await run(t, { tasks: ["T1"], attempts: { T1: [{ review: "BLOQUEADO" }, {}] } });
  assert.equal(card.result.status, "sucesso");
  assert.equal(card.result.rodadas_correcao, 1);
  const [task] = deriveTasks(card.events, card.result).tasks;
  assert.deepEqual([task.estado, task.correcoes], ["concluída", 1]);
  assert.deepEqual(deriveConsumo(card.events).groups.filter((g) => g.papel === "correcao").map((g) => [g.task, g.rodada]), [["T1", 1]]);
  assert.equal(published.length, 1);
});

test("segunda reprovação falha a task, não executa a seguinte e não publica", async (t) => {
  const { card, roles, published } = await run(t, { tasks: ["T1", "T2"], attempts: { T1: [{ review: "BLOQUEADO" }, { review: "BLOQUEADO" }] } });
  assert.equal(card.result.status, "falha");
  assert.equal(card.result.rodadas_correcao, 1);
  assert.ok(!roles.some(([, task]) => task === "T2"));
  assert.deepEqual(published, []);
  const view = deriveTasks(card.events, card.result);
  const byId = Object.fromEntries(view.tasks.map((x) => [x.id, x]));
  assert.notEqual(byId.T1.estado, "concluída");
  assert.equal(byId.T1.correcoes, 1);
  assert.equal(byId.T2.estado, "pendente");
  // Uma reprovação na execução inicial e outra na única correção, ambas por reprovação (não operacional).
  assert.deepEqual(failedEvents(card, "execução").map((e) => e.causa), ["reprovação"]);
  assert.deepEqual(failedEvents(card, "correção").map((e) => e.causa), ["reprovação"]);
});

test("timeout é falha operacional, com consumo parcial e sem correção nem publicação", async (t) => {
  const { card, published } = await run(t, { tasks: ["T1"], timeout_s: 1, attempts: { T1: [{ dev: "timeout" }] } });
  assert.equal(card.result.status, "falha");
  assert.equal(card.result.rodadas_correcao, 0);
  assert.match(card.result.motivo, /tempo limite|prazo/i);
  assert.deepEqual(published, []);
  assert.deepEqual(failedEvents(card, "execução").map((e) => e.causa), ["operacional"]);
  const developer = deriveConsumo(card.events).groups.find((g) => g.papel === "desenvolvedor");
  assert.equal(developer.completo, false);
  assert.equal(developer.total, null);
});

test("erro sem causa comprovada não é apresentado como defeito do código", async (t) => {
  const { card, published } = await run(t, { tasks: ["T1"], attempts: { T1: [{ dev: "erro" }] } });
  assert.equal(card.result.status, "falha");
  assert.equal(card.result.rodadas_correcao, 0);
  assert.deepEqual(published, []);
  const [task] = deriveTasks(card.events, card.result).tasks;
  assert.equal(task.estado, "falhou");
  assert.match(task.erro, /falha operacional/);
  assert.doesNotMatch(task.erro, /reprovad/);
});

test("task ativa sem evento final fica com causa desconhecida, nunca como reprovação", () => {
  const events = [{ etapa: "planejamento", estado: "concluída", plano: [{ id: "T1", titulo: "A" }] }, { etapa: "execução", estado: "iniciada", task: "T1" }];
  const [task] = deriveTasks(events, { status: "falha", etapa: "execução" }).tasks;
  assert.equal(task.estado, "interrompida, causa desconhecida");
});

test("métricas indisponíveis não bloqueiam a task nem aparecem como zero", async (t) => {
  const { card } = await run(t, { tasks: ["T1"], attempts: { T1: [{ tokens: "ausente" }] } });
  assert.equal(card.result.status, "sucesso");
  const groups = deriveConsumo(card.events).groups;
  assert.deepEqual(groups.map((g) => g.papel), ["pm", "arquiteto", "revisor_plano"]);
  assert.ok(groups.every((g) => g.entrada > 0));
});
