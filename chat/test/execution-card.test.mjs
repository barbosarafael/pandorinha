import { test } from "node:test";
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { ExecutionCard } from "../components/execution-card.mjs";

const render = (execution) => renderToStaticMarkup(createElement(ExecutionCard, { execution }));

test("mostra apenas etapa atual confirmada pelo último evento", () => {
  const execution = { running: true, elapsedMs: 2300, result: null, events: [] };
  assert.match(render(execution), /Etapa atual: aguardando evento/);
  execution.events = [{ etapa: "execução", estado: "iniciada" }, { etapa: "execução", estado: "concluída" }];
  const html = render(execution);
  assert.match(html, /Etapa atual: aguardando evento/);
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
  assert.match(html, /Correções: 2/);
  assert.match(html, /CI: não confirmado/);
  assert.match(html, /Abrir PR/);
  assert.match(html, /aria-live="polite"/);
});

test("destaca evento iniciado e CI confirmado apenas pelo resultado", () => {
  const html = render({ running: true, elapsedMs: 0, events: [{ etapa: "correção", estado: "iniciada", rodada: 2 }], result: null });
  assert.match(html, /Etapa atual: correção — rodada 2/);
  const done = render({ running: false, elapsedMs: 1000, events: [], result: { status: "sucesso", etapa: "CI", motivo: "Concluído.", rodadas_correcao: 0 } });
  assert.match(done, /CI: aprovado/);
  assert.match(done, /Correções: 0/);
});
