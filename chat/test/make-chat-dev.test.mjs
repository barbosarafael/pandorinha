import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const shellQuote = (value) => `'${value.replaceAll("'", "'\\''")}'`;

function runMake(failAt) {
  const temp = mkdtempSync(join(tmpdir(), "make-chat-dev-"));
  try {
    const log = join(temp, "calls");
    const script = `#!/bin/sh
printf '%s|%s|%s\\n' "$(basename "$0")" "$*" "$PWD" >> "$CALL_LOG"
if [ "$1" = "$FAIL_AT" ]; then exit 1; fi
`;
    for (const command of ["git", "npm"]) {
      writeFileSync(join(temp, command), script, { mode: 0o755 });
    }
    const result = spawnSync("make", ["chat-dev", `GIT=sh ${shellQuote(join(temp, "git"))}`, `NPM=sh ${shellQuote(join(temp, "npm"))}`], {
      cwd: root,
      env: { ...process.env, PATH: `${temp}:${process.env.PATH}`, CALL_LOG: log, FAIL_AT: failAt ?? "" },
      encoding: "utf8",
    });
    return { result, calls: existsSync(log) ? readFileSync(log, "utf8").trim().split("\n") : [] };
  } finally {
    rmSync(temp, { recursive: true, force: true });
  }
}

test("chat-dev atualiza main e inicia npm dentro de chat", () => {
  const { result, calls } = runMake();
  assert.equal(result.status, 0, result.stderr);
  assert.deepEqual(calls, [
    `git|switch main|${root}`,
    `git|pull --ff-only origin main|${root}`,
    `npm|run dev|${join(root, "chat")}`,
  ]);
});

test("chat-dev não inicia o servidor se a atualização falhar", () => {
  const { result, calls } = runMake("pull");
  assert.notEqual(result.status, 0);
  assert.deepEqual(calls, [`git|switch main|${root}`, `git|pull --ff-only origin main|${root}`]);
});
