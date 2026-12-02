import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

test("interface oferece retentativa de carregamento sem repetir seleção", async () => {
  const page = await readFile(new URL("../app/page.tsx", import.meta.url), "utf8");
  assert.match(page, /Tentar carregar novamente/);
  assert.match(page, /onClick=\{\(\) => loadHistory\(\)\}/);
});
