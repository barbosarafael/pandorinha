import { spawn as spawnProcess } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { randomUUID } from "node:crypto";

async function prepare(demand) {
  const dir = await mkdtemp(path.join(tmpdir(), "pandorinha-chat-"));
  const file = path.join(dir, "demanda.txt");
  await writeFile(file, demand, { mode: 0o600 });
  return { demand: file, result: path.join(dir, "resultado.json"), cleanup: () => rm(dir, { recursive: true, force: true }) };
}

export function createExecution(options = {}) {
  const root = options.root ?? path.resolve(process.cwd(), "..");
  const spawn = options.spawn ?? spawnProcess;
  const prepareFiles = options.prepare ?? prepare;
  const readResult = options.readResult ?? (async (file) => JSON.parse(await readFile(file, "utf8")));
  let current = null;

  return {
    get(session) {
      return current?.session === session ? { running: current.running, events: current.events, result: current.result } : null;
    },
    async start(session, input) {
      if (!session || input?.approved !== true) throw new Error("É necessária a aprovação explícita.");
      if (typeof input.demand !== "string" || !input.demand.trim() || input.demand.length > 20000) throw new Error("Demanda inválida.");
      if (current?.running) throw new Error("Já existe uma demanda em andamento.");
      const job = current = { session, running: true, events: [{ etapa: "preparação" }], result: null };
      let files;
      try {
        files = await prepareFiles(input.demand.trim());
        const branch = `chat/demanda-${randomUUID()}`;
        const base = process.env.PANDORINHA_EXECUTION_BASE || "main";
        const child = spawn("python3", [path.join(root, "scripts/run_e08.py"), "--base", base, "--branch", branch,
          "--title", "Demanda solicitada pelo Chat", "--demand", files.demand, "--result", files.result],
        { cwd: root, shell: false, stdio: ["ignore", "pipe", "pipe"], env: { ...process.env, PYTHONUNBUFFERED: "1", PANDORINHA_CHAT_EVENTS: "1" } });
        let buffer = "";
        child.stdout.setEncoding("utf8");
        child.stdout.on("data", (chunk) => {
          buffer += chunk;
          const lines = buffer.split("\n");
          buffer = lines.pop().slice(-4096);
          for (const line of lines) {
            if (!line.startsWith("PANDORINHA_EVENT ")) continue;
            try {
              const event = JSON.parse(line.slice(17));
              if (["preparação", "execução", "correção", "publicação", "CI"].includes(event.etapa))
                job.events.push({ etapa: event.etapa });
            } catch { /* Ignore output that is not a valid progress event. */ }
          }
        });
        // Docker/model output may contain sensitive data; do not send it to the browser.
        child.stderr.resume();
        let finished = false;
        const finish = async (code) => {
          if (finished) return;
          finished = true;
          try { job.result = await readResult(files.result); }
          catch { job.result = { status: "falha", etapa: "execução", motivo: "Processo terminou sem resultado válido." }; }
          if (code !== 0 && job.result?.status === "sucesso")
            job.result = { ...job.result, status: "falha", motivo: "O processo terminou com erro; sucesso não confirmado." };
          job.running = false;
          await files.cleanup().catch(() => {});
        };
        child.once("error", () => finish(null));
        child.once("close", finish);
      } catch (error) {
        job.running = false;
        if (files) await files.cleanup();
        throw error;
      }
    },
  };
}

export const execution = globalThis.__pandorinhaExecution ??= createExecution();
