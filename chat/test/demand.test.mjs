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
});

test("exige início explícito de usuário", () => {
  assert.throws(() => prepareDemand([{ role: "user", text: "Algo" }], null, ""), /início/i);
  assert.throws(() => prepareDemand([{ role: "assistant", text: "Algo" }], 0, ""), /início/i);
});

test("aceita demanda consolidada ou perguntas, mas não resposta inválida", () => {
  assert.deepEqual(parsePreparation('{"demanda":"Criar tela azul, sem animações.","perguntas":[]}'), { demanda: "Criar tela azul, sem animações.", perguntas: [] });
  assert.deepEqual(parsePreparation('{"demanda":"","perguntas":["Qual cor?"]}'), { demanda: "", perguntas: ["Qual cor?"] });
  assert.throws(() => parsePreparation('{"demanda":"Algo","perguntas":["Qual cor?"]}'), /resposta/i);
  assert.throws(() => parsePreparation("texto livre"), /resposta/i);
});
