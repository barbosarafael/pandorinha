import { createHash, randomUUID } from "node:crypto";
import { mkdir, readFile, rename, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import { homedir } from "node:os";
import { observation } from "./observation.mjs";
import { usage } from "./consumo.mjs";
import { progress, validateSummary } from "./execution-summary.mjs";
import { validTitle } from "./title.mjs";
import { DEMAND_LIMIT } from "./demand.mjs";
import { DECISION, DECISION_REASON, DECISION_STAGES, sanitizeQuestion } from "./decision.mjs";
import { validModels, validPlan, validReviewReason } from "./plan.mjs";
import infrastructureMessages from "./infrastructure-messages.json" with { type: "json" };

export const RESULT_STAGES = ["preparação", "planejamento", "execução", "correção", "implementação", "revisão", "testes", "publicação", "CI"];
const reasons = [...Object.values(infrastructureMessages), "Processo concluído.", "Existem alterações locais na cópia de base.", "A base local está à frente ou divergente da base remota.", "Não foi possível buscar a base remota.", "Não foi possível confirmar a base remota.", "O CI não foi concluído dentro do tempo limite.", "O CI não foi confirmado: não foi possível consultar os checks.", "A etapa não foi concluída.", "Processo terminou sem resultado válido.", "O processo terminou com erro; sucesso não confirmado.", "Execução interrompida pelo reinício; resultado não confirmado.",
  // Textos de limites anteriores (5 h até o E2-T3; 5 h 10 min até o E3-T1; 6 h 20 min até o E3-T2),
  // mantidos para cartões já persistidos.
  "A execução excedeu o limite de segurança de 7 horas e 30 minutos e foi encerrada.",
  "A execução excedeu o limite de segurança de 7 horas e 30 minutos; o encerramento não foi confirmado e é necessária inspeção do host.",
  "A execução excedeu o limite de segurança de 6 horas e 20 minutos e foi encerrada.",
  "A execução excedeu o limite de segurança de 6 horas e 20 minutos; o encerramento não foi confirmado e é necessária inspeção do host.",
  "A execução excedeu o limite de segurança de 5 horas e foi encerrada.",
  "A execução excedeu o limite de segurança de 5 horas e 10 minutos e foi encerrada.",
  "A execução excedeu o limite de segurança de 5 horas e 10 minutos; o encerramento não foi confirmado e é necessária inspeção do host.",
  "A execução excedeu o limite de segurança de 5 horas; o encerramento não foi confirmado e é necessária inspeção do host."];

export function validateCard(card) {
  if (!card || typeof card !== "object" || !/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(card.id) ||
      typeof card.running !== "boolean" || !Number.isFinite(card.elapsedMs) || card.elapsedMs < 0 ||
      !Array.isArray(card.events) || card.events.length > 10000) throw Error("Snapshot de execução corrompido.");
  const events = card.events.map((event) => {
    // Consumo inválido é descartado; observação e progresso inválidos continuam corrompendo o cartão.
    if (event?.tipo === "consumo") return usage(event);
    if (event?.tipo === "observacao") {
      const clean = observation(event);
      if (!clean || clean.execucao_id !== null && clean.execucao_id !== card.id) throw Error("Snapshot de execução corrompido.");
      return clean;
    }
    const clean = progress(event);
    if (!clean) throw Error("Snapshot de execução corrompido.");
    return clean;
  }).filter(Boolean);
  let result = null;
  if (card.result !== null) {
    const r = card.result;
    const decision = r?.status === DECISION;
    if (!r || (decision ? !DECISION_STAGES.includes(r.etapa) || r.motivo !== DECISION_REASON || sanitizeQuestion(r.pergunta) !== r.pergunta
          : !["sucesso", "falha"].includes(r.status) || !RESULT_STAGES.includes(r.etapa) || !reasons.includes(r.motivo) || r.pergunta !== undefined) ||
        (r.rodadas_correcao !== undefined && ![0, 1, 2, 3].includes(r.rodadas_correcao)) ||
        (r.pr !== undefined && (typeof r.pr !== "string" || !/^https:\/\/github\.com\/barbosarafael\/pandorinha\/pull\/[0-9]+$/.test(r.pr))) ||
        (r.plano !== undefined && (!validPlan(r.plano) || r.plano.some((task) => Object.keys(task).length !== 2))) ||
        (r.parecer_motivo !== undefined && (!validReviewReason(r.parecer_motivo) || r.motivo !== infrastructureMessages.PLAN_REJECTED)) ||
        (r.modelos !== undefined && !validModels(r.modelos)))
      throw Error("Snapshot de execução corrompido.");
    result = { status: r.status, etapa: r.etapa, motivo: r.motivo, ...(decision ? { pergunta: r.pergunta } : {}), ...(r.rodadas_correcao !== undefined ? { rodadas_correcao: r.rodadas_correcao } : {}), ...(r.pr ? { pr: r.pr } : {}), ...(r.plano ? { plano: r.plano.map(({ id, titulo }) => ({ id, titulo })) } : {}), ...(r.parecer_motivo !== undefined ? { parecer_motivo: r.parecer_motivo } : {}), ...(r.modelos ? { modelos: r.modelos.map((item) => ({ ...item })) } : {}) };
  }
  if (card.running && result || !card.running && !result) throw Error("Snapshot de execução corrompido.");
  if (card.endedAt !== undefined && (card.running || !Number.isInteger(card.endedAt) || Math.abs(card.endedAt) > 8640000000000000)) throw Error("Snapshot de execução corrompido.");
  if (card.demand !== undefined && (typeof card.demand !== "string" || !card.demand.trim() || card.demand.length > DEMAND_LIMIT)) throw Error("Snapshot de execução corrompido.");
  if (card.truncated !== undefined && typeof card.truncated !== "boolean") throw Error("Snapshot de execução corrompido.");
  const summary = validateSummary(card.summary);
  return { id: card.id, running: card.running, events, result, elapsedMs: card.elapsedMs,
    ...(card.endedAt !== undefined ? { endedAt: card.endedAt } : {}),
    ...(validTitle(card.title) ? { title: card.title } : {}),
    ...(card.demand !== undefined ? { demand: card.demand } : {}),
    ...(summary ? { summary } : {}),
    ...((card.summary !== undefined && !summary || card.summaryUnconfirmed === true) ? { summaryUnconfirmed: true } : {}),
    ...(card.truncated ? { truncated: true } : {}) };
}

export function createExecutionStore(dir = process.env.PANDORINHA_EXECUTION_DIR || path.join(process.env.XDG_DATA_HOME || path.join(homedir(), ".local", "share"), "pandorinha", "execution")) {
  const queues = new Map();
  const filename = (session) => path.join(dir, `${createHash("sha256").update(session).digest("hex")}.json`);
  return {
    async load(session) {
      await queues.get(session)?.catch(() => {});
      let text;
      try { text = await readFile(filename(session), "utf8"); }
      catch (error) { if (error.code === "ENOENT") return null; throw new Error("Armazenamento de execução inacessível.", { cause: error }); }
      try { const record = JSON.parse(text); if (record.version !== 1) throw Error(); return validateCard(record.card); }
      catch (error) { throw new Error("Snapshot de execução corrompido.", { cause: error }); }
    },
    save(session, card) {
      const snapshot = validateCard(card);
      const previous = queues.get(session) ?? Promise.resolve();
      const pending = previous.catch(() => {}).then(async () => {
        const target = filename(session);
        const temp = `${target}.${randomUUID()}.tmp`;
        try {
          await mkdir(dir, { recursive: true, mode: 0o700 });
          await writeFile(temp, JSON.stringify({ version: 1, card: snapshot }), { mode: 0o600, flag: "wx" });
          await rename(temp, target);
        } catch (error) {
          await rm(temp, { force: true }).catch(() => {});
          throw new Error("Armazenamento de execução inacessível.", { cause: error });
        }
      });
      queues.set(session, pending);
      pending.finally(() => { if (queues.get(session) === pending) queues.delete(session); }).catch(() => {});
      return pending;
    },
  };
}
