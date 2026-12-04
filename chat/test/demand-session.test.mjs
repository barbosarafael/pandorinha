import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { prepareWithSession } from "../lib/demand-session.mjs";

function fakeApi(mode) {
  const calls = [];
  const events = [
    { type: "server.connected" },
    { type: "session.text.delta", data: { sessionID: "other", delta: "ignore" } },
    { type: "session.text.delta", data: { sessionID: "temp", delta: '{"demanda":"Tela azul","perguntas":[]}' } },
    { type: "session.execution.succeeded", data: { sessionID: "temp" } },
  ];
  const api = {
    session: {
      get: async () => ({ location: { directory: "/workspace" }, model: { providerID: "openai", id: "existing" } }),
      create: async (input) => { calls.push(["create", input]); return { id: "temp" }; },
      prompt: async (input) => { calls.push(["prompt", input]); if (mode === "failure") throw new Error("failed"); },
      interrupt: async (input) => { calls.push(["interrupt", input]); },
      remove: async (input) => { calls.push(["remove", input]); },
    },
    event: {
      subscribe: ({ signal }) => ({
        async *[Symbol.asyncIterator]() {
          yield events[0];
          if (mode !== "success") {
            await new Promise((resolve) => signal.addEventListener("abort", resolve, { once: true }));
            return;
          }
          yield* events.slice(1);
        },
      }),
    },
  };
  return { api, calls };
}

test("preparação usa sessão isolada, modelo do chat e limpa após sucesso", async () => {
  const { api, calls } = fakeApi("success");
  const result = await prepareWithSession(api, "chat", "prompt", { timeoutMs: 1000 });
  assert.equal(result, '{"demanda":"Tela azul","perguntas":[]}');
  assert.deepEqual(calls[0][1].permissions, [{ action: "*", resource: "*", effect: "deny" }]);
  assert.deepEqual(calls[0][1].model, { providerID: "openai", id: "existing" });
  assert.deepEqual(calls.at(-1), ["remove", { sessionID: "temp" }]);
});

test("falha e timeout interrompem e removem somente sessão temporária", async () => {
  for (const mode of ["failure", "timeout"]) {
    const { api, calls } = fakeApi(mode);
    await assert.rejects(prepareWithSession(api, "chat", "prompt", { timeoutMs: 25 }));
    assert.ok(calls.some(([action, value]) => action === "interrupt" && value.sessionID === "temp"));
    assert.deepEqual(calls.at(-1), ["remove", { sessionID: "temp" }]);
  }
});

test("timeout durante conexão não inicia prompt após encerramento", async () => {
  const { api, calls } = fakeApi("timeout");
  let connect;
  api.event.subscribe = () => ({
    async *[Symbol.asyncIterator]() {
      await new Promise((resolve) => { connect = resolve; });
      yield { type: "server.connected" };
    },
  });
  await assert.rejects(prepareWithSession(api, "chat", "prompt", { timeoutMs: 25 }));
  connect();
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(calls.some(([action]) => action === "prompt"), false);
  assert.deepEqual(calls.at(-1), ["remove", { sessionID: "temp" }]);
});

test("mudanças de contexto invalidam o rascunho e estão bloqueadas durante preparação", async () => {
  const page = await readFile(new URL("../app/page.tsx", import.meta.url), "utf8");
  assert.match(page, /id="demand-start"[^>]*disabled=\{busy\}[^>]*onChange=\{\(e\) => \{[^}]*setDraft\(null\)/);
  assert.match(page, /aria-label="Mensagem"[^>]*disabled=\{busy\}[^>]*onChange=\{\(e\) => \{[^}]*setDraft\(null\)/);
});

test("seleção manual é opcional e aprovação explícita continua obrigatória", async () => {
  const page = await readFile(new URL("../app/page.tsx", import.meta.url), "utf8");
  assert.match(page, /<details[^>]*>[\s\S]*id="demand-start"/);
  assert.doesNotMatch(page, /if \(demandStart === null\)/);
  assert.match(page, /approved: true/);
  assert.match(page, /<textarea id="demand"/);
});

test("a aprovação cobre somente plano derivado dentro dos limites da demanda", async () => {
  const page = await readFile(new URL("../app/page.tsx", import.meta.url), "utf8");
  assert.match(page, /plano técnico derivado/);
  assert.match(page, /objetivo, critérios de aceite, restrições e escopo/);
  assert.match(page, /decisão material não autorizada/);
  assert.match(page, /merge permanece humano/);
});

test("a aprovação exige escolha explícita de implementação e avisa sobre validação operacional", async () => {
  const page = await readFile(new URL("../app/page.tsx", import.meta.url), "utf8");
  assert.match(page, /validaç[ãa]o operacional[^<]*não (?:é|são) suportad/i);
  assert.match(page, /kind:\s*executionKind/);
  assert.match(page, /executionKind !== "implementacao"/);
  assert.match(page, /<textarea id="demand"[^>]*disabled=\{busy\}[^>]*onChange=\{\(e\) => \{ setDraft\(e\.target\.value\); setExecutionKind\(""\);/);
  assert.match(page, /<select id="execution-kind"[^>]*disabled=\{busy\}/);
  assert.match(page, /<button[^>]*disabled=\{busy\}[^>]*onClick=\{\(\) => setDraft\(null\)\}>Cancelar/);
});
