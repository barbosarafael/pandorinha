import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { createExecution } from "../lib/execution.mjs";

test("progresso posterior ao limite substitui observação e mantém resumo", async () => {
  let child;
  const execution = createExecution({
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    spawn: () => {
      child = new EventEmitter();
      child.stdout = new PassThrough();
      child.stderr = new PassThrough();
      return child;
    },
  });
  await execution.start("s", { demand: "teste", title: "Teste", approved: true, kind: "implementacao" });
  const line = (value) => `PANDORINHA_EVENT ${JSON.stringify(value)}\n`;
  const obs = { tipo: "observacao", versao: 1, atividade: "shell", estado: "concluida", execucao_id: null, atividade_id: null, recebido_em: "2026-12-03T12:00:00Z", rodada: 0 };
  child.stdout.write(line(obs).repeat(10001));
  child.stdout.write(line({ etapa: "CI", estado: "iniciada" }));
  const card = execution.get("s");
  assert.equal(card.events.length, 10000);
  assert.equal(card.events.at(-1).etapa, "CI");
  assert.equal(card.truncated, true);
  assert.equal(card.summary.lastProgress.etapa, "CI");
  assert.equal(card.summary.lastObservationAt, obs.recebido_em);
});
