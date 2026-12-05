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
