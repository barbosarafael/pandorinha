import { test } from "node:test";
import assert from "node:assert/strict";
import { createExecutionRequests } from "../lib/execution-requests.mjs";

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((r, fail) => { resolve = r; reject = fail; });
  return { promise, resolve, reject };
}

test("GET anterior e GET durante POST não substituem nova execução", async () => {
  const old = deferred();
  const post = deferred();
  const seen = [];
  const controller = createExecutionRequests((value) => seen.push(value));
  const first = controller.update(() => old.promise);
  const starting = controller.start(() => post.promise);
  await controller.update(async () => ({ id: "old-during" }));
  post.resolve({ id: "new", running: true });
  await starting;
  old.resolve({ id: "old", running: false, endedAt: 123 });
  await first;
  assert.deepEqual(seen, [{ id: "new", running: true }]);
});

test("GETs fora de ordem não revertem acompanhamento e erros obsoletos são ignorados", async () => {
  const old = deferred();
  const current = deferred();
  const seen = [];
  const controller = createExecutionRequests((value) => seen.push(value));
  const first = controller.update(() => old.promise);
  const second = controller.update(() => current.promise);
  current.resolve({ id: "new" });
  await second;
  old.resolve({ id: "old" });
  await first;
  assert.deepEqual(seen, [{ id: "new" }]);
  const obsolete = deferred();
  const third = controller.update(() => obsolete.promise);
  await controller.update(async () => ({ id: "newest" }));
  obsolete.reject(Error("erro antigo"));
  await third;
  assert.deepEqual(seen, [{ id: "new" }, { id: "newest" }]);
});

test("falha de POST permite consultas subsequentes; stop ignora respostas pendentes", async () => {
  const seen = [];
  const controller = createExecutionRequests((value) => seen.push(value));
  await assert.rejects(controller.start(async () => { throw Error("falha"); }), /falha/);
  await controller.update(async () => ({ id: "after" }));
  const pending = deferred();
  const request = controller.update(() => pending.promise);
  controller.stop();
  pending.resolve({ id: "late" });
  await request;
  assert.deepEqual(seen, [{ id: "after" }]);
});
