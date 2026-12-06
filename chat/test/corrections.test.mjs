import { test } from "node:test";
import assert from "node:assert/strict";
import { progress } from "../lib/execution-summary.mjs";
import { executionMarkdown } from "../components/execution-export.mjs";
import { validateCard } from "../lib/execution-store.mjs";

// E3-T3: até 2 correções das tasks + 1 do CI; a rodada global vai até 3.
test("E3-T3: rodada 3 (correção do CI) é aceita e 4 é rejeitada", () => {
  assert.deepEqual(progress({ etapa: "correção", estado: "iniciada", rodada: 3 }),
    { etapa: "correção", estado: "iniciada", rodada: 3 });
  assert.equal(progress({ etapa: "correção", estado: "iniciada", rodada: 4 }), null);
  const text = executionMarkdown({ id: "12345678-1234-4123-8123-123456789abc", running: false, elapsedMs: 1000,
    events: [{ etapa: "correção", estado: "falhou", rodada: 3 }],
    result: { status: "falha", etapa: "CI", motivo: "x", rodadas_correcao: 3 } });
  assert.doesNotMatch(text, /desconhecido/);
  assert.match(text, /^Correções: 3$/m);
  assert.match(text, /correção — rodada 3: falhou/);
});

test("E3-T3: cartões com o texto do limite de 7 h 30 min continuam válidos", () => {
  const base = { id: "12345678-1234-1234-1234-123456789abc", running: false, events: [], elapsedMs: 0 };
  assert.ok(validateCard({ ...base, result: { status: "falha", etapa: "execução",
    motivo: "A execução excedeu o limite de segurança de 7 horas e 30 minutos e foi encerrada." } }));
});
