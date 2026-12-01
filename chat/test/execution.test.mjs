import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { createExecution } from "../lib/execution.mjs";

test("a demanda aprovada aciona somente o E08 com argumentos controlados e mostra progresso real", async () => {
  let invocation;
  let approvedText;
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  const execution = createExecution({
    root: "/projeto",
    spawn: (...args) => { invocation = args; return child; },
    prepare: async (text) => { approvedText = text; return { demand: "/tmp/demanda", result: "/tmp/resultado", cleanup: async () => {} }; },
    readResult: async () => ({ status: "sucesso", etapa: "CI", motivo: "checks concluídos", pr: "https://github.com/barbosarafael/pandorinha/pull/99" }),
  });
  await assert.rejects(execution.start("sessão", { demand: "teste" }), /aprovação/);
  await execution.start("sessão", { demand: "  Uma demanda real\n", approved: true });
  assert.equal(approvedText, "  Uma demanda real\n");
  assert.equal(invocation[0], "python3");
  assert.equal(invocation[1][0], "/projeto/scripts/run_e08.py");
  assert.equal(invocation[2].shell, false);
  assert.ok(!invocation[1].includes("Uma demanda real"));
  await assert.rejects(execution.start("outra", { demand: "outra", approved: true }), /andamento/);
  child.stdout.write('PANDORINHA_EVENT {"etapa":"execução"}\n');
  assert.equal(execution.get("sessão").events.at(-1).etapa, "execução");
  assert.equal(execution.get("outra"), null);
  child.emit("close", 0);
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(execution.get("sessão").result.pr, "https://github.com/barbosarafael/pandorinha/pull/99");
  assert.equal(execution.get("sessão").running, false);
});

test("falha de processo é apresentada sem inventar sucesso ou CI", async () => {
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  const execution = createExecution({
    root: "/projeto", spawn: () => child,
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    readResult: async () => { throw new Error("sem resultado"); },
  });
  await execution.start("sessão", { demand: "Demanda", approved: true });
  child.emit("close", 1);
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(execution.get("sessão").result.status, "falha");
  assert.notEqual(execution.get("sessão").result.etapa, "CI aprovado");
});

test("um processo que falha não pode apresentar resultado de sucesso", async () => {
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  const execution = createExecution({
    root: "/projeto", spawn: () => child,
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    readResult: async () => ({ status: "sucesso", etapa: "CI", motivo: "checks concluídos" }),
  });
  await execution.start("sessão", { demand: "Demanda", approved: true });
  child.emit("close", 1);
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(execution.get("sessão").result.status, "falha");
});
