import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createExecution } from "../lib/execution.mjs";
import { createExecutionStore, validateCard } from "../lib/execution-store.mjs";
import { validModels, validPlan } from "../lib/plan.mjs";
import { ExecutionCard } from "../components/execution-card.mjs";
import messages from "../lib/infrastructure-messages.json" with { type: "json" };

const plano = [{ id: "T1", titulo: "Gerar CSV" }, { id: "T2", titulo: "Botão" }];

async function run(result, events = []) {
  const dir = await mkdtemp(path.join(tmpdir(), "pandorinha-plan-"));
  try {
    const store = createExecutionStore(dir);
    let finished;
    const done = new Promise((resolve) => { finished = resolve; });
    const child = new EventEmitter();
    child.stdout = new PassThrough();
    child.stderr = new PassThrough();
    const execution = createExecution({
      store, spawn: () => child,
      prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => { finished(); } }),
      readResult: async () => result,
    });
    await execution.start("s", { resultado: "R", fora_escopo: "F", criterios: "a\nb", title: "Teste", approved: true, kind: "implementacao" });
    for (const event of events) child.stdout.write(`PANDORINHA_EVENT ${JSON.stringify(event)}\n`);
    await new Promise((resolve) => setImmediate(resolve));
    child.emit("close", result.status === "sucesso" ? 0 : 1);
    await done;
    const live = execution.get("s");
    // Gravações enfileiradas podem terminar depois da limpeza: aguarda o cartão final.
    let restored;
    for (let i = 0; i < 100 && !restored?.result; i++) {
      await new Promise((resolve) => setTimeout(resolve, 10));
      restored = await createExecution({ store }).get("s");
    }
    return { live, restored };
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}

test("E2-T2: plano válido e etapa de planejamento sobrevivem à persistência", async () => {
  const { live, restored } = await run(
    { status: "sucesso", etapa: "CI", motivo: "x", rodadas_correcao: 0, plano: plano.map((t) => ({ ...t, objetivo: "SECRET" })) },
    [{ etapa: "planejamento", estado: "iniciada" }, { etapa: "planejamento", estado: "concluída" }]);
  assert.deepEqual(live.result.plano, plano);
  assert.deepEqual(restored.result, live.result);
  assert.deepEqual(restored.events.map((e) => e.etapa), ["planejamento", "planejamento"]);
  assert.equal(restored.summary.transitions.planejamento.estado, "concluída");
  assert.ok(!JSON.stringify(restored).includes("SECRET"));
});

test("E2-T2: falhas de planejamento exibem mensagens fixas e o motivo da revisão", async () => {
  const invalid = await run({ status: "falha", etapa: "planejamento", codigo: "PLAN_INVALID", motivo: "SECRET", rodadas_correcao: 0 });
  assert.equal(invalid.live.result.motivo, messages.PLAN_INVALID);
  assert.deepEqual(invalid.restored.result, invalid.live.result);
  const rejected = await run({ status: "falha", etapa: "planejamento", codigo: "PLAN_REJECTED", motivo: "SECRET",
    parecer_motivo: "T1 não cobre C2", rodadas_correcao: 0 });
  assert.equal(rejected.live.result.motivo, messages.PLAN_REJECTED);
  assert.equal(rejected.live.result.parecer_motivo, "T1 não cobre C2");
  assert.deepEqual(rejected.restored.result, rejected.live.result);
});

test("falha operacional na correção mostra o motivo real, inclusive após reinício", async () => {
  // Resultado real (execução ae1341d5): etapa "correção" era rejeitada e virava "sem resultado válido".
  const { live, restored } = await run({ status: "falha", etapa: "correção", motivo: "SECRET", rodadas_correcao: 1,
    codigo: "OPENCODE_EXECUTION_FAILED", plano: [{ id: "T1", titulo: "Documentar o fluxo de planejamento" }] });
  assert.equal(live.result.etapa, "correção");
  assert.equal(live.result.motivo, messages.OPENCODE_EXECUTION_FAILED);
  assert.equal(live.result.rodadas_correcao, 1);
  assert.deepEqual(restored.result, live.result);
});

test("E2-T2: plano ou motivo malformados são descartados, sem motivo fora de PLAN_REJECTED", async () => {
  for (const bad of [[], [{ id: "T 1", titulo: "x" }], [{ id: "T1", titulo: "a‮" }], [{ id: "T1", titulo: "x" }, { id: "T1", titulo: "y" }],
    Array.from({ length: 5 }, (_, i) => ({ id: `T${i}`, titulo: "x" })), "T1", [{ id: "T1", titulo: "x".repeat(121) }]]) {
    const { live } = await run({ status: "falha", etapa: "planejamento", codigo: "PLAN_REJECTED", plano: bad, parecer_motivo: "‮" });
    assert.equal(live.result.plano, undefined);
    assert.equal(live.result.parecer_motivo, undefined);
  }
  const other = await run({ status: "falha", etapa: "execução", codigo: "OPENCODE_TIMEOUT", parecer_motivo: "x" });
  assert.equal(other.live.result.parecer_motivo, undefined);
});

test("E2-T2: validateCard rejeita plano adulterado e aceita cartões antigos sem plano", () => {
  const base = { id: "12345678-1234-1234-1234-123456789abc", running: false, events: [], elapsedMs: 0,
    result: { status: "sucesso", etapa: "CI", motivo: "Processo concluído." } };
  assert.deepEqual(validateCard(base).result, base.result);
  assert.deepEqual(validateCard({ ...base, result: { ...base.result, plano } }).result.plano, plano);
  for (const result of [{ ...base.result, plano: [{ id: "T1", titulo: "x", extra: 1 }] },
    { ...base.result, plano: [] }, { ...base.result, parecer_motivo: "x" }])
    assert.throws(() => validateCard({ ...base, result }), /corrompido/);
  assert.equal(validateCard({ ...base, events: [{ etapa: "planejamento", estado: "falhou" }],
    result: { status: "falha", etapa: "planejamento", motivo: messages.PLAN_REJECTED, parecer_motivo: "x" } }).result.parecer_motivo, "x");
});

test("E2-T2: cartão mostra plano e motivo como texto puro", () => {
  assert.ok(validPlan(plano));
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: { running: false, elapsedMs: 0, events: [],
    result: { status: "falha", etapa: "planejamento", motivo: messages.PLAN_REJECTED, plano: [{ id: "T1", titulo: "<b>x</b>" }], parecer_motivo: "<a href=x>y</a>" } } }));
  assert.match(html, /T1 — &lt;b&gt;x&lt;\/b&gt;/);
  assert.match(html, /Motivo da revisão do plano: &lt;a href=x&gt;y&lt;\/a&gt;/);
  assert.doesNotMatch(html, /<b>x<\/b>|<a href=x>/);
});

const modelos = [
  { papel: "pm", nivel: null, modelo: "openai/gpt-5.6-luna#low" },
  { papel: "arquiteto", nivel: "alta", modelo: "openai/gpt-6-sol#high" },
  { papel: "revisor_final", nivel: "alta", modelo: "openai/gpt-6.1-terra#high", aplicado: false },
  { papel: "correcao", nivel: "alta", modelo: "openai/gpt-6.1-sol#high", rodada: 1 },
];

test("E2-T3: validModels aceita só papel, nível e modelo openai conhecidos", () => {
  assert.ok(validModels(modelos));
  for (const bad of [
    [], "x", [{ ...modelos[0], papel: "outro" }], [{ ...modelos[0], nivel: "extrema" }],
    [{ ...modelos[0], modelo: "claude-agent/sonnet" }], [{ ...modelos[0], modelo: "openai/x#hihg" }],
    [{ ...modelos[0], extra: 1 }], [{ ...modelos[1], aplicado: false }],
    [{ ...modelos[3], rodada: 4 }], [{ ...modelos[1], rodada: 1 }], Array(18).fill(modelos[0]),
  ]) assert.equal(validModels(bad), false, JSON.stringify(bad).slice(0, 80));
});

test("E3-T1: modelos por task — task só em desenvolvedor/correção/revisor e sem repetir", () => {
  const dev = (task) => ({ papel: "desenvolvedor", nivel: "baixa", modelo: "openai/gpt-6.1-sol#low", task });
  const full = [...modelos.slice(0, 3), { papel: "revisor_plano", nivel: null, modelo: "openai/gpt-6.1-terra#low" },
    dev("T1"), dev("T2"), dev("T3"), dev("T4"), { ...modelos[3], task: "T2" }, { ...modelos[3], rodada: 2 }];
  assert.equal(full.length, 10);
  assert.ok(validModels(full));
  for (const bad of [
    [dev("T1"), dev("T1")], [dev("T 1")], [dev(1)], [{ ...modelos[1], task: "T1" }], [{ ...modelos[0], task: "T1" }],
  ]) assert.equal(validModels(bad), false, JSON.stringify(bad).slice(0, 80));
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: { running: false, elapsedMs: 0, events: [],
    result: { status: "sucesso", etapa: "CI", motivo: "Processo concluído.", modelos: full } } }));
  assert.match(html, /Desenvolvedor T3 \(baixa\): openai\/gpt-6.1-sol#low/);
  assert.match(html, /Correção T2, rodada 1 \(alta\)/);
});

test("E3-T2: revisor final aplicado por task e rodada; formato antigo continua válido", () => {
  const review = (task, rodada = 0) => ({ papel: "revisor_final", nivel: "media", modelo: "openai/gpt-6.1-terra#medium",
    aplicado: true, rodada, ...(task ? { task } : {}) });
  const dev = (task) => ({ papel: "desenvolvedor", nivel: "media", modelo: "openai/gpt-6.1-sol#medium", task });
  const correction = (rodada, task) => ({ papel: "correcao", nivel: "media", modelo: "openai/gpt-6.1-sol#medium",
    rodada, ...(task ? { task } : {}) });
  // Pior caso (E3-T3): 3 de planejamento + 4 tasks + 3 correções (2 de tasks + 1 do CI) + 7 revisões = 17.
  const full = [modelos[0], modelos[1], { papel: "revisor_plano", nivel: null, modelo: "openai/gpt-6.1-terra#low" },
    ...["T1", "T2", "T3", "T4"].flatMap((t) => [dev(t), review(t)]),
    correction(1, "T3"), review("T3", 1), correction(2, "T4"), review("T4", 2), correction(3), review(undefined, 3)];
  assert.equal(full.length, 17);
  assert.ok(validModels(full));
  assert.equal(validModels([...full, review("T1")]), false);
  assert.ok(validModels([modelos[2]]));  // cartão antigo (E2-T3/E3-T1)
  for (const bad of [
    [{ ...modelos[2], task: "T1" }], [{ ...modelos[2], rodada: 0 }], [{ ...review("T1"), rodada: 4 }],
    [{ ...review("T1"), rodada: undefined }], [{ ...review("T 1") }], [{ ...review("T1"), aplicado: "sim" }],
    [{ papel: "revisor_final", nivel: "media", modelo: "openai/x", aplicado: true }],
  ]) assert.equal(validModels(bad), false, JSON.stringify(bad).slice(0, 80));
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: { running: false, elapsedMs: 0, events: [],
    result: { status: "sucesso", etapa: "CI", motivo: "Processo concluído.", modelos: full } } }));
  assert.match(html, /Revisor final T2 \(media\): openai\/gpt-6.1-terra#medium/);
  assert.match(html, /Revisor final T4, rodada 2 \(media\)/);
  assert.match(html, /Revisor final, rodada 3 \(media\)/);
  assert.doesNotMatch(html, /Revisor final T2[^<]*não aplicado/);
});

test("E3-T2: cartões com o texto do limite de 6 h 20 min continuam válidos", () => {
  const base = { id: "12345678-1234-1234-1234-123456789abc", running: false, events: [], elapsedMs: 0 };
  assert.ok(validateCard({ ...base, result: { status: "falha", etapa: "execução",
    motivo: "A execução excedeu o limite de segurança de 6 horas e 20 minutos e foi encerrada." } }));
});

test("E2-T3: modelos sobrevivem à persistência; inválidos são descartados", async () => {
  const { live, restored } = await run({ status: "falha", etapa: "planejamento", codigo: "PLAN_REJECTED",
    parecer_motivo: "Arquiteto: x", modelos, rodadas_correcao: 0 });
  assert.deepEqual(live.result.modelos, modelos);
  assert.deepEqual(restored.result, live.result);
  const bad = await run({ status: "falha", etapa: "preparação", codigo: "MODEL_CONFIG_INVALID",
    modelos: [{ papel: "pm", nivel: null, modelo: "anthropic/x" }] });
  assert.equal(bad.live.result.modelos, undefined);
  assert.equal(bad.live.result.motivo, messages.MODEL_CONFIG_INVALID);
});

test("E2-T3: validateCard rejeita modelos adulterados e aceita cartões antigos", () => {
  const base = { id: "12345678-1234-1234-1234-123456789abc", running: false, events: [], elapsedMs: 0,
    result: { status: "sucesso", etapa: "CI", motivo: "Processo concluído." } };
  assert.deepEqual(validateCard({ ...base, result: { ...base.result, modelos } }).result.modelos, modelos);
  assert.throws(() => validateCard({ ...base, result: { ...base.result, modelos: [{ ...modelos[0], extra: 1 }] } }), /corrompido/);
  // Cartões persistidos antes do E2-T3 com o texto do limite de 5 h continuam válidos.
  assert.ok(validateCard({ ...base, result: { status: "falha", etapa: "execução",
    motivo: "A execução excedeu o limite de segurança de 5 horas e foi encerrada." } }));
});

test("E2-T3: cartão mostra modelos e marca o revisor final não aplicado", () => {
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: { running: false, elapsedMs: 0, events: [],
    result: { status: "sucesso", etapa: "CI", motivo: "Processo concluído.", modelos } } }));
  assert.match(html, /Arquiteto \(alta\): openai\/gpt-6-sol#high/);
  assert.match(html, /PM: openai\/gpt-5.6-luna#low/);
  assert.match(html, /Correção, rodada 1 \(alta\): openai\/gpt-6.1-sol#high/);
  assert.match(html, /Revisor final \(alta\): openai\/gpt-6.1-terra#high — não aplicado; usa o modelo do agente até o E3/);
});
