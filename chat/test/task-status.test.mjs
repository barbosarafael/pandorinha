// E3-T4: lista de tasks derivada só dos eventos e do resultado.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { deriveTasks } from "../lib/task-status.mjs";
import { progress, emptySummary, recordProgress, validateSummary } from "../lib/execution-summary.mjs";
import { validateCard } from "../lib/execution-store.mjs";
import { ExecutionCard } from "../components/execution-card.mjs";

const plano = [{ id: "T1", titulo: "Primeira" }, { id: "T2", titulo: "Segunda" }];
const plan = { etapa: "planejamento", estado: "concluída", plano };
const ev = (etapa, estado, task, extra = {}) => ({ etapa, estado, task, ...(etapa === "correção" ? { rodada: 1 } : {}), ...extra });
const approved = (task) => [ev("execução", "iniciada", task), ev("revisão", "iniciada", task), ev("revisão", "concluída", task), ev("execução", "concluída", task)];
const byId = (view) => Object.fromEntries(view.tasks.map((task) => [task.id, task]));
const running = { running: true };

test("após o plano todas as tasks ficam pendentes, em ordem", () => {
  const view = deriveTasks([plan], null, running);
  assert.deepEqual(view.tasks.map((t) => [t.id, t.titulo, t.estado, t.correcoes]), [["T1", "Primeira", "pendente", 0], ["T2", "Segunda", "pendente", 0]]);
  assert.equal(view.atual, null);
});

test("andamento, revisão e conclusão seguem os eventos; a próxima task fica atual", () => {
  assert.equal(byId(deriveTasks([plan, ev("execução", "iniciada", "T1")], null, running)).T1.estado, "em andamento");
  const reviewing = deriveTasks([plan, ev("execução", "iniciada", "T1"), ev("revisão", "iniciada", "T1")], null, running);
  assert.equal(byId(reviewing).T1.estado, "em revisão");
  assert.equal(reviewing.atual, "T1");
  const view = deriveTasks([plan, ...approved("T1"), ev("execução", "iniciada", "T2")], null, running);
  assert.equal(byId(view).T1.estado, "concluída");
  assert.equal(view.atual, "T2");
});

test("execução concluída sem revisão (decisão necessária) não conclui a task", () => {
  const events = [plan, ev("execução", "iniciada", "T1"), ev("execução", "concluída", "T1")];
  assert.equal(byId(deriveTasks(events, null, running)).T1.estado, "em andamento");
  const ended = deriveTasks(events, { status: "decisão necessária" });
  assert.equal(byId(ended).T1.estado, "interrompida: decisão necessária");
  assert.equal(byId(ended).T2.estado, "pendente");
});

test("reprovação seguida de correção aprovada conclui com uma correção e mantém o erro visível", () => {
  const events = [plan, ev("execução", "iniciada", "T1"), ev("revisão", "iniciada", "T1"), ev("revisão", "concluída", "T1"),
    ev("execução", "falhou", "T1", { causa: "reprovação" })];
  const failed = byId(deriveTasks(events, null, running)).T1;
  assert.equal(failed.estado, "falhou");
  assert.match(failed.erro, /reprovada/);
  const correcting = byId(deriveTasks([...events, ev("correção", "iniciada", "T1")], null, running)).T1;
  assert.deepEqual([correcting.estado, correcting.correcoes], ["em correção", 1]);
  const done = byId(deriveTasks([...events, ev("correção", "iniciada", "T1"), ev("revisão", "iniciada", "T1"), ev("revisão", "concluída", "T1"), ev("correção", "concluída", "T1")], null, running)).T1;
  assert.deepEqual([done.estado, done.correcoes], ["concluída", 1]);
  assert.match(done.erro, /reprovada/);
});

test("falha operacional na revisão difere de reprovação; falha sem causa é desconhecida", () => {
  const operational = byId(deriveTasks([plan, ev("execução", "iniciada", "T1"), ev("revisão", "iniciada", "T1"), ev("revisão", "falhou", "T1"),
    ev("execução", "falhou", "T1", { causa: "operacional" })], { status: "falha" })).T1;
  assert.equal(operational.estado, "falhou");
  assert.match(operational.erro, /falha operacional/);
  assert.doesNotMatch(operational.erro, /reprovada/);
  const unknown = byId(deriveTasks([plan, ev("execução", "iniciada", "T1"), ev("execução", "falhou", "T1")], { status: "falha" })).T1;
  assert.match(unknown.erro, /causa desconhecida/);
});

test("resultado final com task ativa é interrompida; encerramento não confirmado é explícito", () => {
  const events = [plan, ev("execução", "iniciada", "T1"), ev("revisão", "iniciada", "T1")];
  assert.equal(byId(deriveTasks(events, { status: "falha" })).T1.estado, "interrompida, causa desconhecida");
  const view = deriveTasks(events, null, { running: true, unconfirmed: true });
  assert.equal(byId(view).T1.estado, "em revisão (não confirmado)");
  assert.equal(view.atual, null);
});

test("eventos repetidos não duplicam tasks, não contam correção duas vezes nem regridem a conclusão", () => {
  const events = [plan, plan, ...approved("T1"), ...approved("T1"), ev("execução", "iniciada", "T2"), ev("execução", "falhou", "T2", { causa: "reprovação" }),
    ev("correção", "iniciada", "T2"), ev("correção", "iniciada", "T2")];
  const view = deriveTasks(events, null, running);
  assert.equal(view.tasks.length, 2);
  assert.equal(byId(view).T1.estado, "concluída");
  assert.equal(byId(view).T2.correcoes, 1);
});

test("task fora do plano é ignorada e o resultado supre plano ausente nos eventos", () => {
  const view = deriveTasks([ev("execução", "iniciada", "T9"), ev("execução", "iniciada", "T1")], { status: "falha", plano }, {});
  assert.deepEqual(view.tasks.map((t) => t.id), ["T1", "T2"]);
});

test("sem plano usa só ids observados, sem pendentes; sem tasks não há lista", () => {
  const view = deriveTasks([ev("execução", "iniciada", "T2")], null, running);
  assert.deepEqual(view.tasks.map((t) => [t.id, t.titulo]), [["T2", null]]);
  assert.equal(deriveTasks([{ etapa: "preparação", estado: "iniciada" }], null, running), null);
  assert.equal(deriveTasks([], null, running), null);
});

test("progress aceita revisão com task, plano e causa válidos e descarta só o campo inválido", () => {
  assert.deepEqual(progress(plan), plan);
  assert.deepEqual(progress({ ...plan, estado: "iniciada" }), { etapa: "planejamento", estado: "iniciada" });
  assert.deepEqual(progress({ ...plan, plano: [{ id: "T1", titulo: "x", extra: 1 }] }), { etapa: "planejamento", estado: "concluída" });
  assert.deepEqual(progress(ev("revisão", "falhou", "T1")), ev("revisão", "falhou", "T1"));
  assert.equal(progress({ etapa: "revisão", estado: "iniciada" }), null);
  assert.deepEqual(progress(ev("execução", "falhou", "T1", { causa: "operacional" })), ev("execução", "falhou", "T1", { causa: "operacional" }));
  assert.deepEqual(progress(ev("execução", "falhou", "T1", { causa: "outra" })), ev("execução", "falhou", "T1"));
  assert.deepEqual(progress(ev("revisão", "falhou", "T1", { causa: "reprovação" })), ev("revisão", "falhou", "T1"));
  assert.deepEqual(progress(ev("execução", "iniciada", "T1", { causa: "operacional" })), ev("execução", "iniciada", "T1"));
});

test("resumo aceita 4 execuções e 4 revisões e a correção da rodada 3", () => {
  const summary = emptySummary();
  for (const task of ["T1", "T2", "T3", "T4"]) for (const event of approved(task)) recordProgress(summary, progress(event));
  recordProgress(summary, { etapa: "correção", estado: "iniciada", rodada: 3 });
  assert.ok(validateSummary(structuredClone(summary)));
  recordProgress(summary, ev("revisão", "iniciada", "T5"));
  assert.equal(validateSummary(structuredClone(summary)), null);
});

const card = (extra) => ({ id: "00000000-0000-4000-8000-000000000000", running: false, elapsedMs: 0, result: { status: "falha", etapa: "revisão", motivo: "A etapa não foi concluída." }, ...extra });

test("cartão persistido mantém plano, revisão e causa; cartão antigo continua válido", () => {
  const events = [plan, ...approved("T1"), ev("execução", "iniciada", "T2"), ev("execução", "falhou", "T2", { causa: "reprovação" })];
  const loaded = validateCard(JSON.parse(JSON.stringify(card({ events }))));
  assert.deepEqual(loaded.events, events);
  assert.deepEqual(validateCard(card({ events: [{ etapa: "execução", estado: "iniciada", task: "T1" }] })).events.length, 1);
  assert.throws(() => validateCard(card({ events: [{ etapa: "revisão", estado: "iniciada" }] })), /corrompido/);
});

test("cartão mostra a seção Tasks em texto puro, sem duplicar a revisão na linha do tempo", () => {
  const hostile = [{ id: "T1", titulo: "<b>x</b>" }];
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: { running: true, elapsedMs: 0, result: null,
    events: [{ ...plan, plano: hostile }, ev("execução", "iniciada", "T1"), ev("revisão", "iniciada", "T1")] } }));
  assert.match(html, /Tasks/);
  assert.match(html, /T1 — &lt;b&gt;x&lt;\/b&gt;: em revisão — etapa: revisão — correções: 0/);
  assert.match(html, /Task atual/);
  assert.equal(html.match(/revisão — T1: /g).length, 1);
  const old = renderToStaticMarkup(createElement(ExecutionCard, { execution: { running: true, elapsedMs: 0, result: null, events: [] } }));
  assert.doesNotMatch(old, />Tasks</);
});
