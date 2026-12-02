import { test } from "node:test";
import assert from "node:assert/strict";
import config from "../next.config.mjs";

test("limita os workers do build Next.js a um", () => {
  assert.equal(config.experimental.cpus, 1);
});
