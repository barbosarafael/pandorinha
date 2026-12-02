import { spawn as spawnProcess } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { randomUUID } from "node:crypto";
import { validTitle } from "./title.mjs";

const failureMessages = new Map([
  ["LOCAL_CHANGES", "Existem alterações locais na cópia de base."],
  ["BASE_AHEAD_OR_DIVERGED", "A base local está à frente ou divergente da base remota."],
  ["REMOTE_BASE_FETCH_FAILED", "Não foi possível buscar a base remota."],
  ["REMOTE_BASE_CONFIRM_FAILED", "Não foi possível confirmar a base remota."],
  ["CI_TIMEOUT", "O CI não foi concluído dentro do tempo limite."],
  ["CI_UNCONFIRMED", "O CI não foi confirmado: não foi possível consultar os checks."],
]);

function safeResult(result) {
  if (!result || !["sucesso", "falha"].includes(result.status) ||
      !["preparação", "execução", "implementação", "revisão", "testes", "publicação", "CI"].includes(result.etapa))
    throw new Error("Resultado inválido");
  return {
    status: result.status, etapa: result.etapa,
    motivo: result.status === "sucesso" ? "Processo concluído." : failureMessages.get(result.codigo) ?? "A etapa não foi concluída.",
    ...(Number.isInteger(result.rodadas_correcao) && result.rodadas_correcao >= 0 && result.rodadas_correcao <= 2 ? { rodadas_correcao: result.rodadas_correcao } : {}),
    ...(typeof result.pr === "string" && /^https:\/\/github\.com\/barbosarafael\/pandorinha\/pull\/[0-9]+$/.test(result.pr) ? { pr: result.pr } : {}),
  };
}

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
  const now = options.now ?? Date.now;
  let current = null;

  return {
    get(session) {
      return current?.session === session ? { id: current.id, running: current.running, events: current.events, result: current.result, elapsedMs: Math.max(0, (current.endedAt ?? now()) - current.startedAt) } : null;
    },
    async start(session, input) {
      if (!session || input?.approved !== true) throw new Error("É necessária a aprovação explícita.");
      if (typeof input.demand !== "string" || !input.demand.trim() || input.demand.length > 20000) throw new Error("Demanda inválida.");
      if (input.kind !== "implementacao") throw new Error("Escolha implementação; validação operacional não é suportada por este fluxo.");
      if (!validTitle(input.title)) throw new Error("Título inválido: use até 80 caracteres em uma linha.");
      if (current?.running) throw new Error("Já existe uma demanda em andamento.");
      const job = current = { session, running: true, events: [], result: null, startedAt: now(), endedAt: null };
      let files;
      try {
        files = await prepareFiles(input.demand);
        job.id = randomUUID();
        const branch = `chat/demanda-${job.id}`;
        const base = process.env.PANDORINHA_EXECUTION_BASE || "main";
        const child = spawn("python3", [path.join(root, "scripts/run_e08.py"), "--base", base, "--branch", branch,
          `--title=${input.title}`, "--demand", files.demand, "--result", files.result],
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
              if (["preparação", "execução", "correção", "publicação", "CI"].includes(event.etapa) &&
                  ["iniciada", "concluída", "falhou"].includes(event.estado) &&
                  (event.etapa !== "correção" || (Number.isInteger(event.rodada) && event.rodada > 0 && event.rodada <= 2)))
                job.events.push({ etapa: event.etapa, estado: event.estado, ...(event.etapa === "correção" ? { rodada: event.rodada } : {}) });
            } catch { /* Ignore output that is not a valid progress event. */ }
          }
        });
        // Docker/model output may contain sensitive data; do not send it to the browser.
        child.stderr.resume();
        let finished = false;
        const finish = async (code) => {
          if (finished) return;
          finished = true;
          job.endedAt = now();
          try { job.result = safeResult(await readResult(files.result)); }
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
        job.endedAt = now();
        if (files) await files.cleanup();
        throw error;
      }
    },
  };
}

export const execution = globalThis.__pandorinhaExecution ??= createExecution();
