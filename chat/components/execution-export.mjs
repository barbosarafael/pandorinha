const stages = ["preparação", "execução", "correção", "publicação", "CI"];
const states = ["iniciada", "concluída", "falhou"];

export function canExportExecution(execution) {
  return execution?.running === false && (execution.unconfirmed === true || ["sucesso", "falha"].includes(execution.result?.status));
}

export function executionMarkdown(execution) {
  if (!canExportExecution(execution)) throw new Error("Execução não disponível para exportação.");
  const { id, elapsedMs, result, unconfirmed } = execution;
  const uuid = typeof id === "string" && /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(id) ? id : "não disponível";
  const status = unconfirmed ? "não confirmada" : result.status;
  const seconds = Number.isFinite(elapsedMs) && elapsedMs >= 0 ? Math.floor(elapsedMs / 1000) : null;
  const elapsed = seconds === null ? "não disponível" : `${Math.floor(seconds / 60)}min ${String(seconds % 60).padStart(2, "0")}s`;
  const corrections = [0, 1, 2].includes(result?.rodadas_correcao) ? result.rodadas_correcao : "desconhecido";
  const events = Array.isArray(execution.events) ? execution.events.filter((event) =>
    event && stages.includes(event.etapa) && states.includes(event.estado) &&
    (event.etapa !== "correção" || [1, 2].includes(event.rodada))) : [];
  const lines = ["# Resultado da execução", "", `UUID: ${uuid}`, `Status: ${status}`, `Tempo decorrido: ${elapsed}`, `Correções: ${corrections}`, "", "## Etapas", ""];
  lines.push(...(events.length ? events.map((event) =>
    `- ${event.etapa}${event.etapa === "correção" ? ` — rodada ${event.rodada}` : ""}: ${event.estado}`) : ["Não disponíveis."]));
  if (typeof result?.pr === "string" && /^https:\/\/github\.com\/barbosarafael\/pandorinha\/pull\/[0-9]+$/.test(result.pr))
    lines.push("", `PR: ${result.pr}`);
  return `${lines.join("\n")}\n`;
}
