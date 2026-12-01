import { test } from "node:test";
import assert from "node:assert/strict";
import { visibleMessages } from "../lib/messages.mjs";

test("history only includes user and assistant text, in order", () => {
  assert.deepEqual(visibleMessages([
    { role: "user", text: "Olá" },
    { role: "assistant", content: [{ type: "text", text: "Oi" }, { type: "reasoning", text: "privado" }] },
    { role: "system", text: "interno" },
  ]), [{ role: "user", text: "Olá" }, { role: "assistant", text: "Oi" }]);
});
