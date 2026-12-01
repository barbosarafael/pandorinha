import { test } from "node:test";
import assert from "node:assert/strict";
import { visibleMessages, agentFromToolCall, chatPermissions, trackDelegations } from "../lib/messages.mjs";

test("history only includes user and assistant text, in order", () => {
  assert.deepEqual(visibleMessages([
    { type: "user", text: "Olá" },
    { type: "assistant", content: [{ type: "text", text: "Oi" }, { type: "reasoning", text: "privado" }] },
    { type: "system", text: "interno" },
  ]), [{ role: "user", text: "Olá" }, { role: "assistant", text: "Oi" }]);
});

test("shows only real subagent tool calls and retains them in history", () => {
  const call = { type: "tool", name: "subagent", state: { input: { agent: "planner" } } };
  assert.equal(agentFromToolCall(call), "planner");
  assert.equal(agentFromToolCall({ ...call, name: "other" }), null);
  assert.equal(agentFromToolCall({ ...call, state: { input: { agent: "" } } }), null);
  assert.deepEqual(visibleMessages([{ type: "assistant", content: [call] }]), [
    { role: "agent", text: "planner" },
  ]);
});

test("chat permissions explicitly deny host mutation while permitting ECC consultation", () => {
  const effect = (action, resource) => {
    const rules = chatPermissions.filter((r) => (r.action === "*" || r.action === action) &&
      (r.resource === "*" || r.resource === resource));
    return rules.at(-1)?.effect;
  };
  assert.equal(effect("edit", "file"), "deny");
  assert.equal(effect("shell", "touch file"), "deny");
  assert.equal(effect("execute", "*"), "deny");
  assert.equal(effect("subagent", "planner"), "allow");
  assert.equal(effect("subagent", "general"), "deny");
  assert.equal(effect("skill", "tdd-workflow"), "allow");
});

test("a parent completion does not end the stream while a subagent is working", () => {
  const tracker = trackDelegations("parent");
  tracker({ type: "experimental.job.updated", data: { info: { kind: "subagent", sessionID: "other", id: "x", status: "running" } } });
  assert.equal(tracker({ type: "session.execution.succeeded", data: { sessionID: "parent" } }).done, true);
  tracker({ type: "experimental.job.updated", data: { info: { kind: "subagent", sessionID: "parent", id: "job", status: "running" } } });
  assert.equal(tracker({ type: "session.execution.succeeded", data: { sessionID: "parent" } }).done, false);
  tracker({ type: "experimental.job.updated", data: { info: { kind: "subagent", sessionID: "parent", id: "job", status: "completed" } } });
  assert.equal(tracker({ type: "session.execution.succeeded", data: { sessionID: "parent" } }).done, true);
});
