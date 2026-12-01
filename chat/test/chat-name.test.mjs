import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

test("o nome do chat aparece no cabeçalho, nas mensagens e na aba", async () => {
  const page = await readFile(new URL("../app/page.tsx", import.meta.url), "utf8");
  const layout = await readFile(new URL("../app/layout.tsx", import.meta.url), "utf8");
  assert.match(page, /<h1[^>]*>Pandorinha 🐈<\/h1>/u);
  assert.match(page, /message\.role === "user" \? "Você" : "Pandorinha 🐈"/u);
  assert.match(layout, /title: "Pandorinha 🐈"/u);
});
