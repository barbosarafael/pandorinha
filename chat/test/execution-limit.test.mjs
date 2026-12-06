import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { createExecution, EXECUTION_LIMIT_MS, TERMINATION_GRACE_MS } from "../lib/execution.mjs";
import { createExecutionStore } from "../lib/execution-store.mjs";
import messages from "../lib/infrastructure-messages.json" with { type: "json" };

const flush = () => new Promise((resolve) => setImmediate(resolve));
const input = { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title: "Teste", approved: true, kind: "implementacao" };

function harness({ result, store } = {}) {
  const timers = [];
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  child.signals = [];
  child.kill = (signal) => { child.signals.push(signal); return true; };
  let spawned = 0;
  const execution = createExecution({
    store,
    spawn: () => { spawned++; return child; },
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    readResult: async () => { if (!result) throw new Error("sem resultado"); return result; },
    setTimer: (fn, ms) => { const timer = { fn, ms, cleared: false }; timers.push(timer); return timer; },
    clearTimer: (timer) => { if (timer) timer.cleared = true; },
  });
  const fire = (ms) => {
    const timer = timers.find((item) => item.ms === ms && !item.cleared && !item.fired);
    assert.ok(timer, `timer de ${ms} ms ativo`);
    timer.fired = true;
    timer.fn();
  };
  return { execution, child, timers, fire, spawned: () => spawned };
}

test("limites são finitos e cobrem o pior caso interno com folga acima da limpeza", () => {
  assert.equal(EXECUTION_LIMIT_MS, 525 * 60 * 1000);
  // Pior caso do E3-T3 (~491 min: 416 do E3-T2 + correção própria do CI 60 + nova espera do CI 15)
  // mais limpeza de 70 s em até 17 chamadas do OpenCode (15 do E3-T2 + correção do CI e sua revisão).
  assert.ok(EXECUTION_LIMIT_MS > (491 * 60 + 17 * 70) * 1000);
  assert.equal(TERMINATION_GRACE_MS, 90 * 1000);
  assert.ok(TERMINATION_GRACE_MS > 70 * 1000);
});

test("sucesso normal limpa o limite e não sinaliza o processo", async () => {
  const h = harness({ result: { status: "sucesso", etapa: "CI" } });
  await h.execution.start("s", input);
  assert.deepEqual(h.timers.map((t) => t.ms), [EXECUTION_LIMIT_MS]);
  h.child.emit("close", 0);
  await flush();
  assert.ok(h.timers.every((t) => t.cleared));
  assert.deepEqual(h.child.signals, []);
  assert.equal(h.execution.get("s").result.status, "sucesso");
});

test("limite com encerramento confirmado: falha fiel e nova demanda liberada", async () => {
  const h = harness({ result: { status: "falha", etapa: "execução", codigo: "EXECUTION_TERMINATED" } });
  await h.execution.start("s", input);
  h.fire(EXECUTION_LIMIT_MS);
  assert.deepEqual(h.child.signals, ["SIGTERM"]);
  h.child.emit("close", 1);
  await flush();
  assert.ok(h.timers.every((t) => t.cleared || t.fired));
  const card = h.execution.get("s");
  assert.equal(card.running, false);
  assert.equal(card.result.status, "falha");
  assert.equal(card.result.motivo, messages.SAFETY_LIMIT_EXCEEDED);
  await h.execution.start("s2", input);
  assert.equal(h.spawned(), 2);
});

test("limite com fechamento sem confirmação: não confirmado, nunca sucesso, libera com aviso", async () => {
  for (const result of [
    { status: "sucesso", etapa: "CI" },
    { status: "falha", etapa: "execução", codigo: "OPENCODE_STOP_UNCONFIRMED" },
    undefined,
  ]) {
    const h = harness({ result });
    await h.execution.start("s", input);
    h.fire(EXECUTION_LIMIT_MS);
    h.child.emit("close", 0);
    await flush();
    const card = h.execution.get("s");
    assert.equal(card.running, false);
    assert.equal(card.result.status, "falha");
    assert.equal(card.result.motivo, messages.SAFETY_LIMIT_UNCONFIRMED);
    await h.execution.start("s2", input);
    assert.equal(h.spawned(), 2);
  }
});

test("após SIGKILL o resultado nunca diz encerrado", async () => {
  const h = harness({ result: { status: "falha", etapa: "execução", codigo: "EXECUTION_TERMINATED" } });
  await h.execution.start("s", input);
  h.fire(EXECUTION_LIMIT_MS);
  h.fire(TERMINATION_GRACE_MS);
  h.child.emit("close", null);
  await flush();
  assert.equal(h.execution.get("s").result.motivo, messages.SAFETY_LIMIT_UNCONFIRMED);
});

test("sem fechamento após SIGKILL: não confirmado e nova demanda bloqueada", async () => {
  const h = harness();
  await h.execution.start("s", input);
  h.fire(EXECUTION_LIMIT_MS);
  h.fire(TERMINATION_GRACE_MS);
  assert.deepEqual(h.child.signals, ["SIGTERM", "SIGKILL"]);
  const card = h.execution.get("s");
  assert.equal(card.running, true);
  assert.equal(card.unconfirmed, true);
  assert.equal(card.result, null);
  await assert.rejects(h.execution.start("s2", input), /andamento/);
  assert.equal(h.spawned(), 1);
});

test("motivos do limite persistem e sobrevivem ao reinício", async () => {
  const dir = await mkdtemp(path.join(tmpdir(), "pandorinha-limit-test-"));
  try {
    const store = createExecutionStore(dir);
    const h = harness({ store, result: { status: "falha", etapa: "execução", codigo: "EXECUTION_TERMINATED" } });
    await h.execution.start("s", input);
    h.fire(EXECUTION_LIMIT_MS);
    h.child.emit("close", 1);
    await flush();
    await new Promise((resolve) => setTimeout(resolve, 50));
    const restored = await createExecution({ store }).get("s");
    assert.equal(restored.result.motivo, messages.SAFETY_LIMIT_EXCEEDED);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("confirmação usa o código bruto e exige resultado válido", async () => {
  for (const result of [
    { status: "falha", etapa: "inexistente", codigo: "EXECUTION_TERMINATED" },
    { status: "falha", etapa: "execução", codigo: "OUTRO", motivo: messages.EXECUTION_TERMINATED },
  ]) {
    const h = harness({ result });
    await h.execution.start("s", input);
    h.fire(EXECUTION_LIMIT_MS);
    h.child.emit("close", 1);
    await flush();
    assert.equal(h.execution.get("s").result.motivo, messages.SAFETY_LIMIT_UNCONFIRMED);
  }
});
