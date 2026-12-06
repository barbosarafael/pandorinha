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

// E2-T3: modelo solicitado por papel e nível. E3-T1: desenvolvedor uma vez por task (até 4)
// e correção opcionalmente com a task. E3-T2: revisor final aplicado a cada chamada revisada
// (task opcional). E3-T3: rodada global 0..3 (até 2 correções das tasks + 1 do CI); máximo
// 3 de planejamento + 4 tasks + 3 correções + 7 revisões = 17.
// Cartões antigos trazem um único revisor_final com aplicado false.
const MODEL_ROLES = ["pm", "arquiteto", "revisor_plano", "revisor_final", "desenvolvedor", "correcao"];
const LEVELS = ["baixa", "media", "alta"];
const MODEL = /^openai\/[A-Za-z0-9._-]+(#(low|medium|high))?$/;
const TASK_ROLES = ["desenvolvedor", "correcao", "revisor_final"];
export const MODELS_LIMIT = 17;
const appliedReviewer = (item) => item.papel === "revisor_final" && item.aplicado === true;

export function validModels(value) {
  if (!Array.isArray(value) || value.length < 1 || value.length > MODELS_LIMIT) return false;
  const developerTasks = value.filter((item) => item?.papel === "desenvolvedor" && "task" in item).map((item) => item.task);
  if (new Set(developerTasks).size !== developerTasks.length) return false;
  return value.every((item) => {
    if (!item || typeof item !== "object" || !MODEL_ROLES.includes(item.papel) ||
        typeof item.modelo !== "string" || !MODEL.test(item.modelo)) return false;
    const fixed = item.papel === "pm" || item.papel === "revisor_plano";
    const keys = ["papel", "nivel", "modelo",
      ...(item.papel === "revisor_final" ? ["aplicado"] : []),
      ...(item.papel === "correcao" || appliedReviewer(item) ? ["rodada"] : []),
      ...(TASK_ROLES.includes(item.papel) && "task" in item && (item.papel !== "revisor_final" || appliedReviewer(item)) ? ["task"] : [])];
    return (fixed ? item.nivel === null : LEVELS.includes(item.nivel)) &&
      Object.keys(item).length === keys.length && keys.every((key) => key in item) &&
      (item.papel !== "revisor_final" || item.aplicado === false || appliedReviewer(item)) &&
      (item.papel !== "correcao" || [1, 2, 3].includes(item.rodada)) &&
      (!appliedReviewer(item) || [0, 1, 2, 3].includes(item.rodada)) &&
      (!("task" in item) || typeof item.task === "string" && /^[A-Za-z0-9_-]{1,32}$/.test(item.task));
  });
}
