// E2-T2: plano do PM (id e título) e motivo da revisão do plano são texto do
// modelo já sanitizado pelo host; aqui só se aceita o formato exato, exibido como texto puro.
import { sanitizeQuestion } from "./decision.mjs";

export const PLAN_TASK_LIMIT = 4;
const TITLE_LIMIT = 120;

const clean = (value, limit) => typeof value === "string" && sanitizeQuestion(value) === value && [...value].length <= limit;

export function validPlan(value) {
  return Array.isArray(value) && value.length >= 1 && value.length <= PLAN_TASK_LIMIT &&
    value.every((task) => task && typeof task === "object" && typeof task.id === "string" &&
      /^[A-Za-z0-9_-]{1,32}$/.test(task.id) && clean(task.titulo, TITLE_LIMIT)) &&
    new Set(value.map((task) => task.id)).size === value.length;
}

export const validReviewReason = (value) => clean(value, 1000);

// E2-T3: modelo solicitado por papel e nível. No máximo 5 papéis + 2 rodadas de correção.
const MODEL_ROLES = ["pm", "arquiteto", "revisor_plano", "revisor_final", "desenvolvedor", "correcao"];
const LEVELS = ["baixa", "media", "alta"];
const MODEL = /^openai\/[A-Za-z0-9._-]+(#(low|medium|high))?$/;

export function validModels(value) {
  return Array.isArray(value) && value.length >= 1 && value.length <= 8 && value.every((item) => {
    if (!item || typeof item !== "object" || !MODEL_ROLES.includes(item.papel) ||
        typeof item.modelo !== "string" || !MODEL.test(item.modelo)) return false;
    const fixed = item.papel === "pm" || item.papel === "revisor_plano";
    const keys = ["papel", "nivel", "modelo",
      ...(item.papel === "revisor_final" ? ["aplicado"] : []), ...(item.papel === "correcao" ? ["rodada"] : [])];
    return (fixed ? item.nivel === null : LEVELS.includes(item.nivel)) &&
      Object.keys(item).length === keys.length && keys.every((key) => key in item) &&
      (item.papel !== "revisor_final" || item.aplicado === false) &&
      (item.papel !== "correcao" || [1, 2].includes(item.rodada));
  });
}
