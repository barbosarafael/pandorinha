// E3-T4: estado de cada task derivado só dos eventos persistidos e do resultado (fonte única).
// Transições (eventos emitidos por scripts/run_e08.py, em ordem):
//   pendente      → task no plano sem evento
//   em andamento  → execução{task} iniciada
//   em correção   → correção{task} iniciada (conta uma correção)
//   em revisão    → revisão{task} iniciada; revisão concluída volta à fase e marca "revisada"
//   concluída     → execução/correção{task} concluída depois de revisão concluída (terminal)
//   falhou        → execução/correção{task} falhou (causa reprovação | operacional | ausente)
//                   ou revisão{task} falhou (operacional)
// Execução concluída sem revisão (decisão necessária) não conclui a task.
import { DECISION } from "./decision.mjs";

const ACTIVE = ["em andamento", "em revisão", "em correção"];
const FAILURE = { reprovação: "reprovada (implementação, validação ou revisão)", operacional: "falha operacional" };

function taskPlan(events, result) {
  const fromEvent = events.filter((event) => event.etapa === "planejamento" && Array.isArray(event.plano)).at(-1)?.plano;
  const plan = fromEvent ?? result?.plano;
  if (plan) return plan.map(({ id, titulo }) => ({ id, titulo }));
  // Cartões antigos: só ids observados, sem títulos nem pendentes inventados.
  const ids = [...new Set(events.filter((event) => event.task && event.etapa).map((event) => event.task))];
  return ids.length ? ids.map((id) => ({ id, titulo: null })) : null;
}

export function deriveTasks(events, result, { running = false, unconfirmed = false } = {}) {
  const plan = taskPlan(events, result);
  if (!plan) return null;
  const tasks = new Map(plan.map(({ id, titulo }) => [id, { id, titulo, estado: "pendente", etapa: null, correcoes: 0, erro: null, fase: null, revisada: false }]));
  for (const event of events) {
    const task = event.etapa && event.task && tasks.get(event.task);
    if (!task || task.estado === "concluída") continue;
    const { etapa, estado } = event;
    task.etapa = etapa;
    if (etapa === "revisão") {
      if (estado === "iniciada") task.estado = "em revisão";
      else if (estado === "concluída") { task.revisada = true; task.estado = task.fase ?? "em andamento"; }
      else { task.estado = "falhou"; task.erro = `revisão: ${FAILURE.operacional}`; }
    } else if (estado === "iniciada") {
      // Evento repetido da mesma fase não conta nova correção.
      if (etapa === "correção" && !(task.fase === "em correção" && task.estado === "em correção" && !task.revisada)) task.correcoes += 1;
      task.fase = etapa === "correção" ? "em correção" : "em andamento";
      task.estado = task.fase;
      task.revisada = false;
    } else if (estado === "concluída") {
      if (task.revisada) task.estado = "concluída";
    } else {
      task.estado = "falhou";
      task.erro = `${etapa}: ${FAILURE[event.causa] ?? "causa desconhecida"}`;
    }
  }
  const finished = !running && !unconfirmed;
  const list = [...tasks.values()].map(({ fase, revisada, ...task }) => {
    if (!ACTIVE.includes(task.estado)) return task;
    if (unconfirmed) return { ...task, estado: `${task.estado} (não confirmado)` };
    if (finished) return { ...task, estado: result?.status === DECISION ? "interrompida: decisão necessária" : "interrompida, causa desconhecida" };
    return task;
  });
  const atual = running && !unconfirmed ? list.find((task) => ACTIVE.includes(task.estado))?.id ?? null : null;
  return { tasks: list, atual };
}
