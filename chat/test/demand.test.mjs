import { test } from "node:test";
import assert from "node:assert/strict";
import { prepareDemand, parsePreparation, composeDemand, criteriaLines } from "../lib/demand.mjs";

test("prepara contexto delimitado e solicita consolidação e esclarecimentos", () => {
  const prompt = prepareDemand([
    { role: "user", text: "Demanda anterior" },
    { role: "user", text: "Nova demanda" },
    { role: "assistant", text: "Qual cor?" },
    { role: "user", text: "Azul" },
    { role: "agent", text: "planner" },
  ], 1, "Sem animações");
  assert.doesNotMatch(prompt, /Demanda anterior|planner/);
  assert.match(prompt, /Nova demanda/);
  assert.match(prompt, /Sem animações/);
  assert.match(prompt, /ambiguidades/i);
  assert.match(prompt, /JSON/);
  assert.match(prompt, /título.*português/i);
});

test("preparação inclui título contextual válido na mesma resposta", () => {
  const fields = { resultado: "Criar tela azul", fora_escopo: "Animações", criterios: "Tela azul visível" };
  assert.deepEqual(parsePreparation(JSON.stringify({ ...fields, titulo: "Criar tela azul", perguntas: [] })),
    { ...fields, titulo: "Criar tela azul", perguntas: [] });
  for (const titulo of ["", "  ", "x".repeat(81), "a\nb", "a\rb", "a\0b", undefined]) {
    assert.throws(() => parsePreparation(JSON.stringify({ ...fields, titulo, perguntas: [] })), /resposta/i);
  }
});

test("aceita identificação automática e rejeita início manual inválido", () => {
  assert.match(prepareDemand([{ role: "user", text: "Algo" }], null, ""), /Algo/);
  assert.throws(() => prepareDemand([{ role: "assistant", text: "Algo" }], 0, ""), /início/i);
});

test("identificação automática inclui mudanças de assunto, ajustes e demandas anteriores como dados", () => {
  const prompt = prepareDemand([
    { role: "user", text: "Demanda anterior" },
    { role: "assistant", text: "Conversa anterior" },
    { role: "user", text: "Agora outra demanda" },
    { role: "user", text: "Ajuste posterior" },
  ], null, "Restrição pendente");
  for (const text of ["Demanda anterior", "Agora outra demanda", "Ajuste posterior", "Restrição pendente"]) assert.match(prompt, new RegExp(text));
  assert.match(prompt, /anteriores.*contexto/i);
  assert.match(prompt, /não presum/i);
  assert.match(prompt, /ambiguidades/i);
  assert.match(prompt, /dados/i);
});

test("contexto excessivo ou insuficiente gera pergunta sem truncamento", () => {
  assert.deepEqual(prepareDemand([], null, ""), { resultado: "", fora_escopo: "", criterios: "", perguntas: ["Qual é a demanda atual que você deseja preparar?"] });
  const result = prepareDemand([{ role: "user", text: "x".repeat(100001) }], null, "");
  assert.equal(result.resultado, "");
  assert.match(result.perguntas[0], /contexto.*longo/i);
});

test("aceita demanda consolidada ou perguntas, mas não resposta inválida", () => {
  const empty = { resultado: "", fora_escopo: "", criterios: "" };
  assert.deepEqual(parsePreparation(JSON.stringify({ ...empty, perguntas: ["Qual cor?"] })), { ...empty, perguntas: ["Qual cor?"] });
  for (const field of Object.keys(empty))
    assert.throws(() => parsePreparation(JSON.stringify({ ...empty, [field]: "Algo", perguntas: ["Qual cor?"] })), /resposta/i);
  assert.throws(() => parsePreparation('{"demanda":"Algo","titulo":"Algo","perguntas":[]}'), /resposta/i);
  assert.throws(() => parsePreparation("texto livre"), /resposta/i);
});

test("prompt pede resultado esperado, fora do escopo e critérios de aceite separados", () => {
  const prompt = prepareDemand([{ role: "user", text: "Algo" }], null, "");
  for (const key of ["resultado", "fora_escopo", "criterios"]) assert.match(prompt, new RegExp(`"${key}"`));
  assert.match(prompt, /critérios de aceite/i);
});

test("elementos ausentes viram uma pergunta por elemento e não habilitam aprovação", () => {
  const result = parsePreparation(JSON.stringify({ resultado: "Tela azul", fora_escopo: " ", criterios: "", titulo: "Tela azul", perguntas: [] }));
  assert.deepEqual(result, { resultado: "", fora_escopo: "", criterios: "", perguntas: [
    "O que fica fora do escopo desta demanda?",
    "Quais são os critérios de aceite?",
  ] });
  assert.equal(parsePreparation(JSON.stringify({ resultado: "", fora_escopo: "", criterios: "", perguntas: [] })).perguntas.length, 3);
});

test("rejeita tipos inválidos e campos acima do limite", () => {
  const ok = { resultado: "R", fora_escopo: "F", criterios: "C", titulo: "T", perguntas: [] };
  for (const field of ["resultado", "fora_escopo", "criterios"]) {
    assert.throws(() => parsePreparation(JSON.stringify({ ...ok, [field]: 1 })), /resposta/i);
    assert.throws(() => parsePreparation(JSON.stringify({ ...ok, [field]: "x".repeat(6501) })), /resposta/i);
  }
  const max = parsePreparation(JSON.stringify({ ...ok, resultado: "x".repeat(6500), fora_escopo: "y".repeat(6500), criterios: "z".repeat(6500) }));
  assert.ok(composeDemand(max).length <= 20000);
});

test("composeDemand compõe as seções na ordem e rejeita campo vazio", () => {
  assert.equal(composeDemand({ resultado: " R\n", fora_escopo: "F", criterios: "- a\n- b" }),
    "## Resultado esperado\nR\n\n## Fora do escopo\nF\n\n## Critérios de aceite\nC1. - a\nC2. - b");
  assert.throws(() => composeDemand({ resultado: "R", fora_escopo: "  ", criterios: "C" }), /incompleta/i);
  assert.throws(() => composeDemand({ resultado: "R", criterios: "C" }), /incompleta/i);
});

test("E2-T2: critérios numerados um por linha não vazia, no máximo 20", () => {
  assert.equal(composeDemand({ resultado: "R", fora_escopo: "F", criterios: "  a \n\n \t\nb\r\nC1. c" }),
    "## Resultado esperado\nR\n\n## Fora do escopo\nF\n\n## Critérios de aceite\nC1. a\nC2. b\nC3. C1. c");
  assert.deepEqual(criteriaLines("a\n \nb"), ["a", "b"]);
  const twenty = Array.from({ length: 20 }, (_, i) => `c${i}`).join("\n");
  assert.match(composeDemand({ resultado: "R", fora_escopo: "F", criterios: twenty }), /\nC20\. c19$/);
  assert.throws(() => composeDemand({ resultado: "R", fora_escopo: "F", criterios: twenty + "\nmais" }), /20 critérios/);
});
