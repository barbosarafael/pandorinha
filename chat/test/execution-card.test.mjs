import { test } from "node:test";
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { ExecutionCard, formatEndedAt } from "../components/execution-card.mjs";

const render = (execution) => renderToStaticMarkup(createElement(ExecutionCard, { execution }));

test("formata conclusão no fuso local, sem datas inválidas ou fora de quatro dígitos", () => {
  const previous = process.env.TZ;
  try {
    process.env.TZ = "UTC";
    assert.equal(formatEndedAt(0), "01/01/1970 às 00:00:00");
    const time = Date.parse("2026-12-03T01:02:03Z");
    assert.equal(formatEndedAt(time), "03/12/2026 às 01:02:03");
    process.env.TZ = "America/Sao_Paulo";
    assert.equal(formatEndedAt(time), "02/12/2026 às 22:02:03");
    for (const value of [undefined, null, NaN, Infinity, 8640000000000001, 1.5, "0", 8640000000000000]) assert.equal(formatEndedAt(value), null);
  } finally {
    if (previous === undefined) delete process.env.TZ;
    else process.env.TZ = previous;
  }
});

test("data não é renderizada no servidor antes da hidratação", () => {
  const base = { running: false, elapsedMs: 0, events: [], result: null, endedAt: 0 };
  assert.doesNotMatch(render(base), /Encerrada em:/);
  assert.doesNotMatch(render({ ...base, running: true }), /Encerrada em:/);
  assert.doesNotMatch(render({ ...base, unconfirmed: true }), /Encerrada em:/);
});

test("apresenta o tempo decorrido em minutos e segundos preenchidos", () => {
  for (const [elapsedMs, expected] of [
    [0, "0min 00s"],
    [999, "0min 00s"],
    [35000, "0min 35s"],
    [60000, "1min 00s"],
    [125000, "2min 05s"],
    [359000, "5min 59s"],
    [3600000, "60min 00s"],
  ]) {
    const html = render({ running: true, elapsedMs, events: [], result: null });
    assert.ok(html.includes(`Tempo decorrido: ${expected}`), `tempo ${elapsedMs}ms`);
  }
});

test("exibe o UUID existente e oferece cópia sem expor relatórios", async () => {
  const id = "12345678-1234-4123-8123-123456789abc";
  const execution = { id, running: false, elapsedMs: 0, events: [], result: null };
  const html = render(execution);
  assert.match(html, new RegExp(id));
  assert.match(html, /Copiar UUID/);
  assert.doesNotMatch(html, /tentativa-0\.json/);
  const tree = ExecutionCard({ execution });
  function find(node) {
    if (!node || typeof node !== "object") return null;
    if (node.type === "button" && node.props["aria-label"] === "Copiar UUID") return node;
    return (Array.isArray(node.props?.children) ? node.props.children : [node.props?.children]).map(find).find(Boolean);
  }
  const button = find(tree);
  let copied;
  Object.defineProperty(globalThis, "navigator", { configurable: true, value: { clipboard: { writeText: async (text) => { copied = text; } } } });
  try {
    await button.props.onClick();
    assert.equal(copied, id);
  } finally {
    delete globalThis.navigator;
  }
});

test("mostra apenas etapa atual confirmada pelo último evento", () => {
  const execution = { running: true, elapsedMs: 2300, result: null, events: [] };
  assert.match(render(execution), /Etapa atual não confirmada/);
  execution.events = [{ etapa: "execução", estado: "iniciada" }, { etapa: "execução", estado: "concluída" }];
  const html = render(execution);
  assert.match(html, /Etapa atual não confirmada/);
  assert.match(html, /CI: não confirmado/);
  assert.doesNotMatch(html, /Abrir PR/);
});

test("preserva ordem, rodadas, falha e resultado sem inventar CI", () => {
  const html = render({ running: false, elapsedMs: 4000, events: [
    { etapa: "execução", estado: "falhou" },
    { etapa: "correção", estado: "iniciada", rodada: 1 },
    { etapa: "correção", estado: "concluída", rodada: 1 },
  ], result: { status: "falha", etapa: "testes", motivo: "Não passou.", rodadas_correcao: 2, pr: "https://example.com/pr" } });
  assert.ok(html.indexOf("execução") < html.indexOf("correção"));
  assert.match(html, /rodada 1/);
  assert.match(html, /falhou/);
  assert.match(html, /concluída/);
  assert.match(html, /Não passou\./);
  assert.doesNotMatch(html, /Correções:/);
  assert.match(html, /CI: não confirmado/);
  assert.match(html, /Abrir PR/);
  assert.match(html, /aria-live="polite"/);
});

test("identifica o número do PR na URL preservando o link", () => {
  for (const pr of [
    "https://github.com/owner/repo/pull/123",
    "https://github.com/owner/repo/pull/123/?view=full#top",
  ]) {
    const tree = ExecutionCard({ execution: { running: false, elapsedMs: 0, events: [], result: { status: "sucesso", etapa: "execução", motivo: "Concluído.", pr } } });
    const footer = tree.props.children.at(-1);
    const link = footer.props.children[1];
    assert.equal(link.props.href, pr);
    assert.equal(link.props.target, "_blank");
    assert.equal(link.props.rel, "noreferrer");
    assert.match(render({ running: false, elapsedMs: 0, events: [], result: { status: "sucesso", etapa: "execução", motivo: "Concluído.", pr } }), /Abrir PR #123/);
  }
});

test("mantém o link genérico quando a URL não contém número de PR", () => {
  const pr = "https://example.com/pr";
  const html = render({ running: false, elapsedMs: 0, events: [], result: { status: "falha", etapa: "execução", motivo: "Falhou.", pr } });
  assert.match(html, /href="https:\/\/example\.com\/pr"/);
  assert.match(html, /Abrir PR<\/a>/);
});

test("destaca evento iniciado e CI confirmado apenas pelo resultado", () => {
  const html = render({ running: true, elapsedMs: 0, events: [{ etapa: "correção", estado: "iniciada", rodada: 2 }], result: null });
  assert.match(html, /Etapa atual: correção — rodada 2/);
  const done = render({ running: false, elapsedMs: 1000, events: [], result: { status: "sucesso", etapa: "CI", motivo: "Concluído.", rodadas_correcao: 0 } });
  assert.match(done, /CI: aprovado/);
  assert.doesNotMatch(done, /Correções:/);
});

test("apresenta rodadas observadas sem contador isolado enquanto executa", () => {
  const execution = { running: true, elapsedMs: 0, events: [], result: null };
  assert.doesNotMatch(render(execution), /Correções:|rodada 1/);
  execution.events = [{ etapa: "execução", estado: "iniciada" }, { etapa: "correção", estado: "concluída", rodada: 1 }];
  assert.match(render(execution), /rodada 1/);
  execution.events = [
    { etapa: "execução", estado: "iniciada" },
    { etapa: "correção", estado: "iniciada", rodada: 1 },
    { etapa: "correção", estado: "iniciada", rodada: 1 },
    { etapa: "correção", estado: "concluída", rodada: 1 },
  ];
  assert.match(render(execution), /rodada 1/);
  execution.events.push({ etapa: "correção", estado: "iniciada", rodada: 2 });
  assert.match(render(execution), /rodada 2/);
  assert.doesNotMatch(render(execution), /Correções:/);
});

test("após encerramento preserva rodada observada sem inventar contador", () => {
  const execution = { running: false, elapsedMs: 0, events: [
    { etapa: "correção", estado: "iniciada", rodada: 1 },
  ], result: { status: "falha", etapa: "testes", motivo: "Falhou.", rodadas_correcao: 0 } };
  assert.match(render(execution), /rodada 1/);
  assert.doesNotMatch(render(execution), /Correções:/);
  delete execution.result.rodadas_correcao;
  assert.match(render(execution), /rodada 1/);
  execution.result = null;
  assert.match(render(execution), /rodada 1/);
});

test("execução recuperada sem confirmação é neutra e não declara encerramento ou falha", () => {
  const html = render({ running: false, unconfirmed: true, elapsedMs: 2500, events: [], result: null });
  assert.match(html, /não confirmad[ao]/i);
  assert.doesNotMatch(html, /execução encerrada|execução falha|execução sucesso/i);
  assert.doesNotMatch(html, /bg-(?:red|emerald)-400\/15/);
  assert.match(html, /CI: não confirmado/);
});

test("limite sem encerramento confirmado não aparece como em andamento", () => {
  const html = render({ running: true, unconfirmed: true, elapsedMs: 0, events: [], result: null });
  assert.match(html, /Execução não confirmada/);
  assert.match(html, /Encerramento não confirmado/);
  assert.match(html, /nova demanda/i);
  assert.doesNotMatch(html, /em andamento/);
});

test("E4-T2: o cartão distingue CI aprovado, pendente, reprovado e não confirmado", () => {
  const pr = "https://github.com/barbosarafael/pandorinha/pull/7";
  const card = (result) => render({ running: false, elapsedMs: 1, events: [], result: { motivo: "m", pr, ...result } });
  assert.match(card({ status: "sucesso", etapa: "CI", ci: "aprovado" }), /CI: aprovado/);
  assert.match(card({ status: "falha", etapa: "CI", ci: "pendente" }), /CI: pendente/);
  assert.match(card({ status: "falha", etapa: "CI", ci: "reprovado" }), /CI: reprovado/);
  assert.match(card({ status: "falha", etapa: "CI", ci: "nao_confirmado" }), /CI: não confirmado/);
  assert.match(card({ status: "falha", etapa: "CI" }), /CI: não confirmado/);
  // "aprovado" nunca vem de um resultado que não é sucesso.
  assert.match(card({ status: "falha", etapa: "CI", ci: "aprovado" }), /CI: não confirmado/);
  assert.match(card({ status: "falha", etapa: "CI", ci: "reprovado" }), /Abrir PR #7/);
});
