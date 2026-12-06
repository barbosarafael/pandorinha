// E3-T5: consumo de tokens por chamada, derivado só dos eventos persistidos.
import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { usage, deriveConsumo, consumoLines } from "../lib/consumo.mjs";
import { validateCard } from "../lib/execution-store.mjs";
import { createExecution } from "../lib/execution.mjs";
import { ExecutionCard } from "../components/execution-card.mjs";
import { executionMarkdown } from "../components/execution-export.mjs";

const call = (extra = {}) => ({ tipo: "consumo", versao: 1, papel: "desenvolvedor", modelo: "openai/gpt-6-sol#low", task: "T1",
  unidade: "tokens", origem: "opencode:step_finish", passos: 2, entrada: 30, saida: 11, reasoning: 5,
  cache_leitura: 150, cache_escrita: 7, completo: true, ...extra });
const line = (value) => `PANDORINHA_EVENT ${JSON.stringify(value)}\n`;
const tick = () => new Promise((resolve) => setImmediate(resolve));
const card = (events) => ({ id: "f6a183f6-6a50-423c-9bcb-a8d4fbb2fd77", running: false, elapsedMs: 0, events, result: { status: "falha", etapa: "CI", motivo: "O CI não foi confirmado: não foi possível consultar os checks." }, summary: { lastProgress: null } });

test("usage aceita o evento do host e mantém só campos conhecidos", () => {
  assert.deepEqual(usage({ ...call(), cost: 1, texto: "x" }), call());
  assert.deepEqual(usage(call({ rodada: 2, papel: "correcao" })), call({ rodada: 2, papel: "correcao" }));
  const { task, ...withoutTask } = call();
  assert.deepEqual(usage(withoutTask), withoutTask);
});

test("usage aceita null por componente, mas rejeita valores inválidos", () => {
  assert.equal(usage(call({ reasoning: null, cache_leitura: null })).reasoning, null);
  for (const bad of [{ entrada: -1 }, { entrada: 1.5 }, { entrada: "7" }, { entrada: Infinity }, { entrada: 2 ** 60 }, { entrada: undefined },
    { passos: 0 }, { passos: 1.5 }, { completo: "sim" }, { papel: "outro" }, { versao: 2 }, { unidade: "reais" }, { origem: "estimado" },
    { modelo: "" }, { modelo: "m".repeat(129) }, { modelo: "a\nb" }, { task: "T 1" }, { task: "T".repeat(65) }, { rodada: -1 }, { rodada: "1" }, { rodada: 4 }]) {
    assert.equal(usage(call(bad)), null, JSON.stringify(bad));
  }
  assert.equal(usage(null), null);
  assert.equal(usage({ ...call(), tipo: "outro" }), null);
});

test("deriveConsumo é nulo sem eventos de consumo (cartões antigos)", () => {
  assert.equal(deriveConsumo([]), null);
  assert.equal(deriveConsumo([{ etapa: "execução", estado: "iniciada" }]), null);
});

test("agrupa por papel, task, rodada e modelo, sem somar modelos diferentes", () => {
  const view = deriveConsumo([call(), call({ entrada: 5, saida: 1, reasoning: 0, cache_leitura: 0, cache_escrita: 0, passos: 1 }),
    call({ modelo: "claude-agent/haiku" }), call({ papel: "revisor_final", rodada: 0, task: "T1" })]);
  assert.equal(view.groups.length, 3);
  const dev = view.groups[0];
  assert.deepEqual([dev.chamadas, dev.passos, dev.entrada, dev.saida, dev.reasoning, dev.cache_leitura, dev.cache_escrita], [2, 3, 35, 12, 5, 150, 7]);
  assert.equal(dev.completo, true);
  assert.equal(dev.total, 35 + 12 + 5);
});

test("zero real permanece zero e componente ausente em qualquer chamada vira null (parcial)", () => {
  const zero = deriveConsumo([call({ entrada: 0, saida: 0, reasoning: 0, cache_leitura: 0, cache_escrita: 0 })]).groups[0];
  assert.deepEqual([zero.entrada, zero.cache_leitura, zero.total], [0, 0, 0]);
  const partial = deriveConsumo([call(), call({ reasoning: null, completo: false })]).groups[0];
  assert.equal(partial.reasoning, null);
  assert.equal(partial.saida, 22);
  assert.equal(partial.completo, false);
  assert.equal(partial.total, null);
});

test("chamada incompleta impede o total mesmo com os três componentes presentes", () => {
  assert.equal(deriveConsumo([call({ completo: false })]).groups[0].total, null);
});

test("texto: componentes separados, n/d, total rotulado sem cache e nenhum custo", () => {
  const [ok] = consumoLines(deriveConsumo([call()]));
  assert.match(ok, /entrada 30/);
  assert.match(ok, /saída 11/);
  assert.match(ok, /reasoning 5/);
  assert.match(ok, /cache lido 150/);
  assert.match(ok, /cache escrito 7/);
  assert.match(ok, /total \(soma calculada: entrada \+ saída \+ reasoning, sem cache\): 46/);
  assert.doesNotMatch(ok, /custo|cost|\$|R\$/i);
  const [partial] = consumoLines(deriveConsumo([call({ reasoning: null, completo: false })]));
  assert.match(partial, /reasoning n\/d/);
  assert.match(partial, /parcial/);
  assert.match(partial, /total indisponível \(dados parciais\)/);
  assert.doesNotMatch(partial, /total \(soma/);
});

test("validateCard filtra só consumo inválido; progresso inválido continua corrompendo o cartão", () => {
  const events = [{ etapa: "execução", estado: "iniciada" }, call(), call({ entrada: -1 })];
  assert.deepEqual(validateCard(card(events)).events, [{ etapa: "execução", estado: "iniciada" }, call()]);
  assert.throws(() => validateCard(card([call(), { etapa: "inexistente", estado: "iniciada" }])), /corrompido/);
});

test("cartão persistido sem consumo continua válido e não mostra a seção", () => {
  const old = card([{ etapa: "execução", estado: "iniciada" }]);
  assert.deepEqual(validateCard(old).events, old.events);
  assert.doesNotMatch(renderToStaticMarkup(createElement(ExecutionCard, { execution: old })), /Consumo/);
});

test("o cartão mostra a seção Consumo e não trata o evento como progresso na linha do tempo", () => {
  const html = renderToStaticMarkup(createElement(ExecutionCard, { execution: card([{ etapa: "execução", estado: "iniciada", task: "T1" }, call()]) }));
  assert.match(html, /Consumo/);
  assert.match(html, /Desenvolvedor T1/);
  assert.match(html, /entrada 30/);
  assert.doesNotMatch(html, /undefined/);
  assert.equal((html.match(/: <span/g) ?? []).length, 1);
});

test("a exportação ignora o consumo", () => {
  const markdown = executionMarkdown(card([{ etapa: "execução", estado: "iniciada" }, call()]));
  assert.doesNotMatch(markdown, /consumo|tokens/i);
});

function harness() {
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  const execution = createExecution({ spawn: () => child, prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    readResult: async () => ({ status: "sucesso", etapa: "CI", motivo: "Processo concluído." }) });
  return { child, execution };
}
const input = { resultado: "R", fora_escopo: "F", criterios: "C", title: "Teste", approved: true, kind: "implementacao" };

test("evento ao vivo vira consumo, sem alterar o último progresso nem as transições", async () => {
  const { child, execution } = harness();
  await execution.start("s", input);
  child.stdout.write(line({ etapa: "execução", estado: "iniciada", task: "T1" }));
  const before = structuredClone(execution.get("s").summary);
  child.stdout.write(line(call()));
  child.stdout.write(line(call({ entrada: -1 })));
  const view = execution.get("s");
  assert.deepEqual(view.events, [{ etapa: "execução", estado: "iniciada", task: "T1" }, call()]);
  assert.deepEqual(view.summary, before);
});

test("linha de consumo acima de 4096 posições é descartada", async () => {
  const { child, execution } = harness();
  await execution.start("s", input);
  child.stdout.write(line(call({ modelo: "m".repeat(128) })).replace("m".repeat(128), "m".repeat(128) + " ".repeat(5000)));
  assert.deepEqual(execution.get("s").events, []);
});

test("com o cartão cheio, o consumo expulsa a observação mais antiga e nunca um progresso", async () => {
  const { child, execution } = harness();
  await execution.start("s", input);
  const obs = { tipo: "observacao", versao: 1, atividade: "shell", estado: "concluida", execucao_id: null, atividade_id: null, recebido_em: "2026-12-03T12:00:00Z", rodada: 0 };
  child.stdout.write(line({ etapa: "planejamento", estado: "iniciada" }));
  child.stdout.write(line(obs).repeat(9999));
  child.stdout.write(line(call()));
  let view = execution.get("s");
  assert.equal(view.events.length, 10000);
  assert.equal(view.events.at(-1).tipo, "consumo");
  assert.equal(view.events[0].etapa, "planejamento");
  assert.equal(view.truncated, true);
  // Sem observação para expulsar: o consumo é descartado e o progresso fica.
  const full = harness();
  await full.execution.start("s", input);
  for (let i = 0; i < 10000; i++) full.child.stdout.write(line({ etapa: "execução", estado: "iniciada", task: "T1" }));
  full.child.stdout.write(line(call()));
  view = full.execution.get("s");
  assert.equal(view.events.length, 10000);
  assert.ok(view.events.every((event) => event.tipo !== "consumo"));
  assert.equal(view.truncated, true);
});
