import { observation } from "./observation.mjs";

const keys = ["preparação", "planejamento", "execução", "correção:1", "correção:2", "publicação", "CI"];
const states = ["iniciada", "concluída", "falhou"];

export function progress(value) {
  if (!value || !["preparação", "planejamento", "execução", "correção", "publicação", "CI"].includes(value.etapa) ||
      !states.includes(value.estado) || (value.etapa === "correção" && ![1, 2].includes(value.rodada))) return null;
  return { etapa: value.etapa, estado: value.estado, ...(value.etapa === "correção" ? { rodada: value.rodada } : {}) };
}

const key = (event) => event.etapa === "correção" ? `correção:${event.rodada}` : event.etapa;
export const emptySummary = () => ({ lastProgress: null, transitions: {}, failures: {}, lastObservationAt: null });

export function recordProgress(summary, event) {
  summary.lastProgress = event;
  summary.transitions[key(event)] = event;
  if (event.estado === "falhou") summary.failures[key(event)] = event;
}

export function validateSummary(value) {
  if (!value || typeof value !== "object" || Array.isArray(value) ||
      !value.transitions || typeof value.transitions !== "object" || Array.isArray(value.transitions) ||
      !value.failures || typeof value.failures !== "object" || Array.isArray(value.failures)) return null;
  const lastProgress = value.lastProgress === null ? null : progress(value.lastProgress);
  if (value.lastProgress !== null && !lastProgress) return null;
  const transitions = {}, failures = {};
  for (const [source, target, failure] of [[value.transitions, transitions, false], [value.failures, failures, true]]) {
    for (const [name, raw] of Object.entries(source)) {
      const event = progress(raw);
      if (!keys.includes(name) || !event || key(event) !== name || (failure && event.estado !== "falhou")) return null;
      target[name] = event;
    }
  }
  if (lastProgress) {
    const latest = transitions[key(lastProgress)];
    if (!latest || latest.estado !== lastProgress.estado) return null;
  } else if (Object.keys(transitions).length) return null;
  const timestamp = value.lastObservationAt;
  if (!observation({ tipo: "observacao", versao: 1, atividade: "shell", estado: "concluida", execucao_id: null, atividade_id: null, recebido_em: timestamp, rodada: null })) return null;
  return { lastProgress, transitions, failures, lastObservationAt: timestamp };
}
