import { test } from "node:test";
import assert from "node:assert/strict";
import { executionMarkdown, canExportExecution } from "../components/execution-export.mjs";
import { ExecutionCard } from "../components/execution-card.mjs";

const id = "12345678-1234-4123-8123-123456789abc";
const pr = "https://github.com/barbosarafael/pandorinha/pull/42";
const card = { id, running: false, elapsedMs: 125000, events: [
  { etapa: "execução", estado: "falhou" },
  { etapa: "correção", estado: "concluída", rodada: 1 },
], result: { status: "falha", etapa: "testes", motivo: "SEGREDO", rodadas_correcao: 1, pr }, logs: "SEGREDO" };

test("exporta somente campos permitidos de sucesso e falha", () => {
  for (const status of ["sucesso", "falha"]) {
    const text = executionMarkdown({ ...card, result: { ...card.result, status } });
    for (const expected of [id, status, "2min 05s", "execução: falhou", "correção — rodada 1: concluída", "Correções: 1", pr]) assert.ok(text.includes(expected), expected);
    assert.doesNotMatch(text, /SEGREDO|testes/);
  }
});

test("rejeita valores livres e mantém dados ausentes desconhecidos", () => {
  const text = executionMarkdown({ ...card, id: "SEGREDO", elapsedMs: -1,
    events: [{ etapa: "SEGREDO", estado: "iniciada" }, { etapa: "correção", estado: "falhou", rodada: "SEGREDO" }],
    result: { status: "falha", motivo: "SEGREDO", rodadas_correcao: 3, pr: `${pr}?SEGREDO` } });
  assert.doesNotMatch(text, /SEGREDO|github\.com/);
  assert.match(text, /desconhecido/);
  assert.match(text, /não disponível/);
});

test("apenas resultados encerrados e recuperação não confirmada são exportáveis", () => {
  assert.equal(canExportExecution(card), true);
  assert.equal(canExportExecution({ ...card, running: true }), false);
  assert.equal(canExportExecution({ ...card, result: null }), false);
  const recovered = { ...card, result: null, unconfirmed: true };
  assert.equal(canExportExecution(recovered), true);
  assert.match(executionMarkdown(recovered), /não confirmada/);
  assert.match(executionMarkdown(recovered), /Correções: desconhecido/);
});

function find(node) {
  if (!node || typeof node !== "object") return null;
  if (node.type === "button" && node.props["aria-label"] === "Exportar execução em Markdown") return node;
  return (Array.isArray(node.props?.children) ? node.props.children : [node.props?.children]).map(find).find(Boolean);
}

test("botão baixa o cartão atual e não baixa durante execução", async () => {
  const button = find(ExecutionCard({ execution: card }));
  assert.equal(button.props.disabled, false);
  let blob, revoked, clicked = false;
  const doc = globalThis.document, create = URL.createObjectURL, revoke = URL.revokeObjectURL;
  const link = { click() { clicked = true; } };
  globalThis.document = { createElement: () => link };
  URL.createObjectURL = (value) => { blob = value; return "blob:execucao"; };
  URL.revokeObjectURL = (value) => { revoked = value; };
  try {
    button.props.onClick();
    assert.equal(await blob.text(), executionMarkdown(card));
    assert.equal(blob.type, "text/markdown;charset=utf-8");
    assert.equal(link.download, "execucao-pandorinha.md");
    assert.equal(clicked, true);
    assert.equal(revoked, "blob:execucao");
    const active = find(ExecutionCard({ execution: { ...card, running: true } }));
    assert.equal(active.props.disabled, true);
    clicked = false;
    active.props.onClick();
    assert.equal(clicked, false);
  } finally {
    globalThis.document = doc;
    URL.createObjectURL = create;
    URL.revokeObjectURL = revoke;
  }
});
