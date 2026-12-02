import { test } from "node:test";
import assert from "node:assert/strict";
import { prepareDemand, parsePreparation } from "../lib/demand.mjs";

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
  assert.deepEqual(parsePreparation('{"demanda":"Criar tela azul","titulo":"Criar tela azul","perguntas":[]}'),
    { demanda: "Criar tela azul", titulo: "Criar tela azul", perguntas: [] });
  for (const titulo of ["", "  ", "x".repeat(81), "a\nb", "a\rb", "a\0b"]) {
    assert.throws(() => parsePreparation(JSON.stringify({ demanda: "Algo", titulo, perguntas: [] })), /resposta/i);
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
  assert.deepEqual(prepareDemand([], null, ""), { demanda: "", perguntas: ["Qual é a demanda atual que você deseja preparar?"] });
  const result = prepareDemand([{ role: "user", text: "x".repeat(100001) }], null, "");
  assert.equal(result.demanda, "");
  assert.match(result.perguntas[0], /contexto.*longo/i);
});

test("aceita demanda consolidada ou perguntas, mas não resposta inválida", () => {
  assert.deepEqual(parsePreparation('{"demanda":"Criar tela azul, sem animações.","titulo":"Criar tela azul","perguntas":[]}'), { demanda: "Criar tela azul, sem animações.", titulo: "Criar tela azul", perguntas: [] });
  assert.deepEqual(parsePreparation('{"demanda":"","perguntas":["Qual cor?"]}'), { demanda: "", perguntas: ["Qual cor?"] });
  assert.throws(() => parsePreparation('{"demanda":"Algo","perguntas":["Qual cor?"]}'), /resposta/i);
  assert.throws(() => parsePreparation("texto livre"), /resposta/i);
});
