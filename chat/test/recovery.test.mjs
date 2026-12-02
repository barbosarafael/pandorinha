import { test } from "node:test";
import assert from "node:assert/strict";
import { candidates, resolveChat, marker } from "../lib/recovery.mjs";

const directory = "/project";
const session = (id, extra = {}) => ({ id, projectID: "project", location: { directory }, metadata: marker, time: { created: 1, updated: 2 }, ...extra });
function mock(items) {
  const calls = [];
  const api = {
    location: { get: async () => ({ directory, project: { id: "project" } }) },
    session: {
      list: async ({ cursor }) => { calls.push("list"); return cursor ? { data: items.slice(2), cursor: {} } : { data: items.slice(0, 2), cursor: { next: "next" } }; },
      create: async (input) => { calls.push(input); return session("new"); },
    },
  };
  return { api, calls };
}
test("identifica apenas sessões marcadas do projeto e diretório, sem filhas ou temporárias", async () => {
  const { api } = mock([session("ok"), session("old", { metadata: {} }), session("child", { parentID: "p" }), session("other", { projectID: "other" }), session("dir", { location: { directory: "/else" } }), session("temp", { title: "Preparação de demanda" })]);
  assert.deepEqual((await candidates(api, directory)).map((s) => s.id), ["ok"]);
});
test("cookie existente preserva acesso sem consultar candidatos", async () => {
  const { api, calls } = mock([]);
  assert.deepEqual(await resolveChat(api, directory, "old"), { id: "old" });
  assert.deepEqual(calls, []);
});
test("sem cookie recupera único candidato e pede escolha em caso de ambiguidade", async () => {
  assert.equal((await resolveChat(mock([session("one")]).api, directory)).id, "one");
  assert.equal((await resolveChat(mock([session("one"), session("two")]).api, directory)).choices.length, 2);
});
test("seleção explícita aceita apenas candidato elegível sem alterar permissões", async () => {
  const { api, calls } = mock([session("one"), session("two")]);
  assert.deepEqual(await resolveChat(api, directory, undefined, "two"), { id: "two" });
  await assert.rejects(resolveChat(api, directory, undefined, "other"), /Conversa inválida/);
  assert.ok(calls.every((call) => call === "list"));
});
test("cria conversa marcada apenas quando não há candidatos", async () => {
  const { api, calls } = mock([]);
  assert.equal((await resolveChat(api, directory)).id, "new");
  assert.deepEqual(calls.at(-1).metadata, marker);
});
test("falha de listagem não cria sessão nem modifica permissões", async () => {
  const { api, calls } = mock([]);
  api.session.list = async () => { throw Error("indisponível"); };
  await assert.rejects(resolveChat(api, directory));
  assert.deepEqual(calls, []);
});
