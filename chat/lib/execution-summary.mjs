import { observation } from "./observation.mjs";

const fixedKeys = ["preparação", "planejamento", "execução", "correção:1", "correção:2", "publicação", "CI"];
const states = ["iniciada", "concluída", "falhou"];
// E3-T1: execução e correção identificam a task atual (mesmo formato do id do plano).
const TASK = /^[A-Za-z0-9_-]{1,32}$/;
const TASK_KEY = /^execução:[A-Za-z0-9_-]{1,32}$/;

export function progress(value) {
  if (!value || !["preparação", "planejamento", "execução", "correção", "publicação", "CI"].includes(value.etapa) ||
      !states.includes(value.estado) || (value.etapa === "correção" && ![1, 2, 3].includes(value.rodada)) ||
      (value.task !== undefined && (!["execução", "correção"].includes(value.etapa) || typeof value.task !== "string" || !TASK.test(value.task)))) return null;
  return { etapa: value.etapa, estado: value.estado, ...(value.etapa === "correção" ? { rodada: value.rodada } : {}),
    ...(value.task !== undefined ? { task: value.task } : {}) };
}

// A rodada de correção é global (única); a execução se repete por task.
const key = (event) => event.etapa === "correção" ? `correção:${event.rodada}` : event.task ? `${event.etapa}:${event.task}` : event.etapa;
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
    const entries = Object.entries(source);
    if (entries.filter(([name]) => TASK_KEY.test(name)).length > 4) return null;
    for (const [name, raw] of entries) {
      const event = progress(raw);
      if (!(fixedKeys.includes(name) || TASK_KEY.test(name)) || !event || key(event) !== name || (failure && event.estado !== "falhou")) return null;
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
