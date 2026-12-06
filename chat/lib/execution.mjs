import { spawn as spawnProcess } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { randomUUID } from "node:crypto";
import { validTitle } from "./title.mjs";
import { usage } from "./consumo.mjs";
import { composeDemand, criteriaLines } from "./demand.mjs";
import { validModels, validPlan, validReviewReason } from "./plan.mjs";
import { DECISION, DECISION_REASON, DECISION_STAGES, sanitizeQuestion } from "./decision.mjs";
import { createExecutionStore, validateCard, RESULT_STAGES } from "./execution-store.mjs";
import { observation, ObservationDedup } from "./observation.mjs";
import { emptySummary, progress, recordProgress } from "./execution-summary.mjs";
import infrastructureMessages from "./infrastructure-messages.json" with { type: "json" };

const failureMessages = new Map([
  ...Object.entries(infrastructureMessages),
  ["LOCAL_CHANGES", "Existem alterações locais na cópia de base."],
  ["BASE_AHEAD_OR_DIVERGED", "A base local está à frente ou divergente da base remota."],
  ["REMOTE_BASE_FETCH_FAILED", "Não foi possível buscar a base remota."],
  ["REMOTE_BASE_CONFIRM_FAILED", "Não foi possível confirmar a base remota."],
  ["CI_TIMEOUT", "O CI não foi concluído dentro do tempo limite."],
  ["CI_UNCONFIRMED", "O CI não foi confirmado: não foi possível consultar os checks."],
]);

// Limite de segurança, não de qualidade: acima do pior caso interno (~491 min:
// instalação 11 + PM 10 + arquiteto 10 + revisão do plano 10 + 4 tasks × (desenvolvedor
// 10 + validações 40 + revisor 10) + 2 correções de tasks × (10 + 40 + 10) + CI 15 +
// 1 correção do CI (10 + 40 + 10) + CI 15; E3-T3), com margem para a limpeza do Python
// (70 s × 17 chamadas do OpenCode ≈ 20 min). A folga antes do SIGKILL supera essa limpeza.
export const EXECUTION_LIMIT_MS = (8 * 60 + 45) * 60 * 1000;
export const TERMINATION_GRACE_MS = 90 * 1000;

function safeResult(result) {
  if (result?.status === DECISION) {
    const pergunta = sanitizeQuestion(result.pergunta);
    if (!DECISION_STAGES.includes(result.etapa) || !pergunta) throw new Error("Resultado inválido");
    return { status: DECISION, etapa: result.etapa, motivo: DECISION_REASON, pergunta, ...extras(result) };
  }
  if (!result || !["sucesso", "falha"].includes(result.status) ||
      !RESULT_STAGES.includes(result.etapa))
    throw new Error("Resultado inválido");
  return {
    status: result.status, etapa: result.etapa,
    motivo: result.status === "sucesso" ? "Processo concluído." : failureMessages.get(result.codigo) ?? "A etapa não foi concluída.",
    ...extras(result),
  };
}

const CI_STATES = new Set(["aprovado", "pendente", "reprovado", "nao_confirmado"]);

function extras(result) {
  return {
    ...(Number.isInteger(result.rodadas_correcao) && result.rodadas_correcao >= 0 && result.rodadas_correcao <= 3 ? { rodadas_correcao: result.rodadas_correcao } : {}),
    ...(typeof result.pr === "string" && /^https:\/\/github\.com\/barbosarafael\/pandorinha\/pull\/[0-9]+$/.test(result.pr) ? { pr: result.pr } : {}),
    ...(CI_STATES.has(result.ci) ? { ci: result.ci } : {}),
    ...(validPlan(result.plano) ? { plano: result.plano.map(({ id, titulo }) => ({ id, titulo })) } : {}),
    ...(result.codigo === "PLAN_REJECTED" && validReviewReason(result.parecer_motivo) ? { parecer_motivo: result.parecer_motivo } : {}),
    ...(validModels(result.modelos) ? { modelos: result.modelos.map((item) => ({ ...item })) } : {}),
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
  // unref: o limite não deve, por si só, manter o processo Node ativo.
  const setTimer = options.setTimer ?? ((fn, ms) => setTimeout(fn, ms).unref());
  const clearTimer = options.clearTimer ?? clearTimeout;
  const store = options.store;
  let current = null;
  const jobs = new Map();
  const writes = new Map();
  const snapshot = (job) => ({ id: job.id, running: job.running, title: job.title, ...(job.demand !== undefined ? { demand: job.demand } : {}), events: job.events.map((event) => ({ ...event })), summary: structuredClone(job.summary), result: job.result && { ...job.result }, ...(job.running && job.unconfirmed ? { unconfirmed: true } : {}), elapsedMs: Math.max(0, (job.endedAt ?? now()) - job.startedAt), ...(!job.running && Number.isInteger(job.endedAt) && Math.abs(job.endedAt) <= 8640000000000000 ? { endedAt: job.endedAt } : {}), ...(job.truncated ? { truncated: true } : {}) });
  const persist = (job) => {
    if (!store) return Promise.resolve();
    let state = writes.get(job.session);
    if (state) { state.next = job; return state.done; }
    state = { next: job, done: null };
    writes.set(job.session, state);
    state.done = (async () => {
      let error;
      while (state.next) {
        const target = state.next;
        state.next = null;
        try { await store.save(target.session, snapshot(target)); }
        catch (e) { target.persistenceError = true; error = e; }
      }
      writes.delete(job.session);
      if (error) throw error;
    })();
    return state.done;
  };
  const persistLater = (job) => { persist(job).catch(() => { job.persistenceError = true; }); };
  const view = (job) => ({ ...snapshot(job), ...(job.persistenceError ? { persistenceError: true } : {}) });

  return {
    get(session) {
      const job = jobs.get(session);
      if (job) return view(job);
      if (!store) return null;
      return store.load(session).then((stored) => {
        if (jobs.has(session)) return view(jobs.get(session));
        if (!stored) return null;
        const card = validateCard(stored);
        return card.running ? { ...card, running: false, unconfirmed: true } : card;
      });
    },
    async start(session, input) {
      if (!session || input?.approved !== true) throw new Error("É necessária a aprovação explícita.");
      if (input.demand !== undefined) throw new Error("Demanda incompleta: formato sem resultado, fora do escopo e critérios não é aceito.");
      const demand = composeDemand(input);
      const criteriaCount = criteriaLines(input.criterios).length;
      if (input.kind !== "implementacao") throw new Error("Escolha implementação; validação operacional não é suportada por este fluxo.");
      if (!validTitle(input.title)) throw new Error("Título inválido: use até 80 caracteres em uma linha.");
      if (current?.running) throw new Error("Já existe uma demanda em andamento.");
      const job = current = { id: randomUUID(), session, title: input.title, demand, running: true, events: [], seen: new ObservationDedup(), summary: emptySummary(), result: null, startedAt: now(), endedAt: null };
      let files;
      try {
        await persist(job);
        jobs.set(session, job);
        files = await prepareFiles(demand);
        const branch = `chat/demanda-${job.id}`;
        const base = process.env.PANDORINHA_EXECUTION_BASE || "main";
        const child = spawn("python3", [path.join(root, "scripts/run_e08.py"), "--base", base, "--branch", branch,
          `--title=${input.title}`, `--criteria-count=${criteriaCount}`, "--demand", files.demand, "--result", files.result],
        { cwd: root, shell: false, stdio: ["ignore", "pipe", "pipe"], env: { ...process.env, PYTHONUNBUFFERED: "1", PYTHONIOENCODING: "utf-8", PANDORINHA_CHAT_EVENTS: "1" } });
        let buffer = "";
        let finished = false;
        child.stdout.setEncoding("utf8");
        child.stdout.on("data", (chunk) => {
          if (finished) return;
          buffer += chunk;
          const lines = buffer.split("\n");
          buffer = lines.pop().slice(-4096);
          for (const line of lines) {
            if (line.length > 4096 || !line.startsWith("PANDORINHA_EVENT ")) continue;
            try {
              const event = JSON.parse(line.slice(17));
              let clean = observation(event);
              if (clean && (clean.execucao_id === null || clean.execucao_id === job.id)) {
                job.summary.lastObservationAt = clean.recebido_em;
                if (clean.atividade_id !== null && !job.seen.add(clean.atividade_id)) { persistLater(job); continue; }
              } else if (event.tipo === "observacao") continue;
              else clean = event.tipo === "consumo" ? usage(event) : progress(event);
              if (clean) {
                if (clean.tipo !== "observacao" && clean.tipo !== "consumo") recordProgress(job.summary, clean);
                if (job.events.length >= 10000) {
                  job.truncated = true;
                  const oldestObservation = job.events.findIndex((item) => item.tipo === "observacao");
                  // Observação e consumo nunca expulsam um evento de progresso.
                  if (clean.tipo === "observacao" || clean.tipo === "consumo" && oldestObservation < 0) { persistLater(job); continue; }
                  job.events.splice(oldestObservation < 0 ? 0 : oldestObservation, 1);
                }
                job.events.push(clean);
                persistLater(job);
              }
            } catch { /* Ignore output that is not a valid progress event. */ }
          }
        });
        // Docker/model output may contain sensitive data; do not send it to the browser.
        child.stderr.resume();
        let killTimer = null;
        let expired = false;
        let killed = false;
        const limitTimer = setTimer(() => {
          expired = true;
          child.kill("SIGTERM");
          killTimer = setTimer(() => {
            killed = true;
            child.kill("SIGKILL");
            // Sem fechamento confirmado: mantém a demanda em andamento e bloqueia novas.
            job.unconfirmed = true;
            persistLater(job);
          }, TERMINATION_GRACE_MS);
        }, EXECUTION_LIMIT_MS);
        const finish = async (code) => {
          if (finished) return;
          finished = true;
          clearTimer(limitTimer);
          clearTimer(killTimer);
          job.endedAt = now();
          let terminated = false;
          try {
            const raw = await readResult(files.result);
            job.result = safeResult(raw);
            terminated = raw.codigo === "EXECUTION_TERMINATED";
          }
          catch { job.result = { status: "falha", etapa: "execução", motivo: "Processo terminou sem resultado válido." }; }
          if (code !== 0 && job.result?.status === "sucesso")
            job.result = { ...job.result, status: "falha", motivo: "O processo terminou com erro; sucesso não confirmado." };
          if (expired) {
            // Encerramento só é confirmado quando o próprio processo registrou a interrupção.
            const confirmed = !killed && terminated;
            const { pergunta, ...rest } = job.result;
            job.result = { ...rest, status: "falha", motivo: infrastructureMessages[confirmed ? "SAFETY_LIMIT_EXCEEDED" : "SAFETY_LIMIT_UNCONFIRMED"] };
          }
          job.running = false;
          job.unconfirmed = false;
          persistLater(job);
          await files.cleanup().catch(() => {});
        };
        child.once("error", () => finish(null));
        child.once("close", finish);
      } catch (error) {
        job.running = false;
        job.endedAt = now();
        if (jobs.get(session) === job) {
          job.result = { status: "falha", etapa: "execução", motivo: "Processo terminou sem resultado válido." };
          persistLater(job);
        }
        if (files) await files.cleanup();
        throw error;
      }
    },
  };
}

export const execution = globalThis.__pandorinhaExecution ??= createExecution({ store: createExecutionStore() });
