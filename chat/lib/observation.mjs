const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
const agents = ["planner", "architect", "code-reviewer", "tdd-guide", "explore", "general"];

export class ObservationDedup {
  #seen = new Set();
  get size() { return this.#seen.size; }
  add(id) {
    if (this.#seen.has(id)) return false;
    this.#seen.add(id);
    if (this.#seen.size > 10000) this.#seen.delete(this.#seen.values().next().value);
    return true;
  }
}

export function observation(value) {
  if (!value || value.tipo !== "observacao" || value.versao !== 1 ||
      !(value.atividade === "shell" && value.estado === "concluida" && value.agente === undefined ||
        value.atividade === "subagent" && value.estado === "chamada_concluida" && agents.includes(value.agente)) ||
      !(value.execucao_id === null || typeof value.execucao_id === "string" && uuid.test(value.execucao_id)) ||
      !(value.atividade_id === null || typeof value.atividade_id === "string" && uuid.test(value.atividade_id)) ||
      !(value.recebido_em === null || typeof value.recebido_em === "string" &&
        /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z$/.test(value.recebido_em) && Number.isFinite(Date.parse(value.recebido_em))) ||
      !(value.rodada === null || Number.isSafeInteger(value.rodada) && value.rodada >= 0)) return null;
  return { tipo: "observacao", versao: 1, atividade: value.atividade, estado: value.estado,
    ...(value.atividade === "subagent" ? { agente: value.agente } : {}),
    execucao_id: value.execucao_id, atividade_id: value.atividade_id, recebido_em: value.recebido_em, rodada: value.rodada };
}
