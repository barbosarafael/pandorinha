const stages = ["preparação", "execução", "correção", "publicação", "CI"];
const states = ["iniciada", "concluída", "falhou"];

export function canExportExecution(execution) {
  return execution?.running === false && (execution.unconfirmed === true || ["sucesso", "falha", DECISION].includes(execution.result?.status));
}

export function executionMarkdown(execution) {
  if (!canExportExecution(execution)) throw new Error("Execução não disponível para exportação.");
  const { id, elapsedMs, result, unconfirmed } = execution;
  const uuid = typeof id === "string" && /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(id) ? id : "não disponível";
  const status = unconfirmed ? "não confirmada" : result.status;
  const seconds = Number.isFinite(elapsedMs) && elapsedMs >= 0 ? Math.floor(elapsedMs / 1000) : null;
  const elapsed = seconds === null ? "não disponível" : `${Math.floor(seconds / 60)}min ${String(seconds % 60).padStart(2, "0")}s`;
  const corrections = [0, 1, 2, 3].includes(result?.rodadas_correcao) ? result.rodadas_correcao : "desconhecido";
  const events = Array.isArray(execution.events) ? execution.events.flatMap((event) => {
    const obs = observation(event);
    if (obs) return [obs];
    return event && stages.includes(event.etapa) && states.includes(event.estado) &&
      (event.etapa !== "correção" || [1, 2, 3].includes(event.rodada)) ? [event] : [];
  }) : [];
  const title = typeof execution.title === "string" ? execution.title.replace(/[\r\n]/g, " ") : null;
  const lines = ["# Resultado da execução", "", ...(title ? [`Título: ${title}`] : []), `UUID: ${uuid}`, `Status: ${status}`, `Tempo decorrido: ${elapsed}`, `Correções: ${corrections}`, "", "## Etapas", ""];
  lines.push(...(events.length ? events.map((event) =>
    event.tipo === "observacao"
      ? `- Observação: ${event.atividade}${event.agente ? ` (${event.agente})` : ""} — ${event.estado}; rodada ${event.rodada ?? "desconhecida"}; recebido em ${event.recebido_em ?? "desconhecido"}; execução ${event.execucao_id ?? "desconhecida"}; atividade ${event.atividade_id ?? "desconhecida"}`
      : `- ${event.etapa}${typeof event.task === "string" && /^[A-Za-z0-9_-]{1,32}$/.test(event.task) ? ` — ${event.task}` : ""}${event.etapa === "correção" ? ` — rodada ${event.rodada}` : ""}: ${event.estado}`) : ["Não disponíveis."]));
  if (execution.truncated === true) lines.push("", "Linha do tempo incompleta: limite de eventos atingido.");
  if (execution.truncated === true && execution.summary?.failures) {
    for (const event of Object.values(execution.summary.failures)) {
      if (event && stages.includes(event.etapa) && event.estado === "falhou" && (event.etapa !== "correção" || [1, 2, 3].includes(event.rodada)))
        lines.push(`Falha registrada: ${event.etapa}${event.rodada != null ? ` — rodada ${event.rodada}` : ""}: falhou`);
    }
  }
  const question = result?.status === DECISION ? sanitizeQuestion(result.pergunta) : null;
  if (question) lines.push("", `Pergunta: ${question.replace(/\n/g, "\n  ")}`);
  if (typeof result?.pr === "string" && /^https:\/\/github\.com\/barbosarafael\/pandorinha\/pull\/[0-9]+$/.test(result.pr))
    lines.push("", `PR: ${result.pr}`);
  return `${lines.join("\n")}\n`;
}
import { observation } from "../lib/observation.mjs";
import { DECISION, sanitizeQuestion } from "../lib/decision.mjs";
