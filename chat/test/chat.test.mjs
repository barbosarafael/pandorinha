import { test } from "node:test";
import assert from "node:assert/strict";
import { visibleMessages } from "../lib/messages.mjs";

test("history only includes user and assistant text, in order", () => {
  assert.deepEqual(visibleMessages([
    { type: "user", text: "Olá" },
    { type: "assistant", content: [{ type: "text", text: "Oi" }, { type: "reasoning", text: "privado" }] },
    { type: "system", text: "interno" },
  ]), [{ role: "user", text: "Olá" }, { role: "assistant", text: "Oi" }]);
});
