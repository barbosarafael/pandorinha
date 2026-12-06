import { createElement as h, useEffect, useState } from "react";
import { CheckCircle2, Circle, Clock3, GitPullRequest, XCircle } from "lucide-react";
import { canExportExecution, executionMarkdown } from "./execution-export.mjs";
import { downloadMarkdown } from "./markdown-download.mjs";
import { DECISION } from "../lib/decision.mjs";
import { deriveTasks } from "../lib/task-status.mjs";
import { deriveConsumo, consumoLines } from "../lib/consumo.mjs";

const styles = {
  iniciada: ["text-indigo-300", Circle],
  concluída: ["text-emerald-300", CheckCircle2],
  falhou: ["text-red-300", XCircle],
};

export function formatEndedAt(value) {
  if (!Number.isInteger(value) || Math.abs(value) > 8640000000000000) return null;
  const date = new Date(value);
  const year = date.getFullYear();
  if (year < 0 || year > 9999) return null;
  const two = (n) => String(n).padStart(2, "0");
  return `${two(date.getDate())}/${two(date.getMonth() + 1)}/${String(year).padStart(4, "0")} às ${two(date.getHours())}:${two(date.getMinutes())}:${two(date.getSeconds())}`;
}

function EndedAt({ value }) {
  const [mounted, setMounted] = useState(false);
  useEffect(() => { setMounted(true); }, []);
  const formatted = mounted ? formatEndedAt(value) : null;
  return formatted && h("p", { className: "px-4 pb-4 text-xs text-zinc-400" }, `Encerrada em: ${formatted}`);
}

const MODEL_ROLE_LABELS = { pm: "PM", arquiteto: "Arquiteto", revisor_plano: "Revisor do plano",
  revisor_final: "Revisor final", desenvolvedor: "Desenvolvedor", correcao: "Correção" };

// E3-T1: execução e correção mostram a task atual.
const stageLabel = (event) => `${event.etapa}${event.task ? ` — ${event.task}` : ""}${event.rodada != null ? ` — rodada ${event.rodada}` : ""}`;

function modelLine(item) {
  const role = MODEL_ROLE_LABELS[item.papel] + (item.task ? ` ${item.task}` : "") + (item.rodada ? `, rodada ${item.rodada}` : "");
  return `${role}${item.nivel ? ` (${item.nivel})` : ""}: ${item.modelo}` +
    (item.aplicado === false ? " — não aplicado; usa o modelo do agente até o E3" : "");
}

export function ExecutionCard({ execution, now }) {
  const { id, running, unconfirmed, elapsedMs, events, result } = execution;
  const last = execution.summary ? execution.summary.lastProgress : (!execution.truncated && !execution.summaryUnconfirmed ? events.filter((event) => event.etapa).at(-1) : null);
  const current = running && !unconfirmed && last?.estado === "iniciada" ? last : null;
  const status = unconfirmed ? "não confirmada" : running ? "em andamento" : result ? result.status : "encerrada";
  const elapsedSeconds = Math.floor(elapsedMs / 1000);
  // "aprovado" só com sucesso; os demais estados vêm do resultado validado (E4-T2).
  const ci = result?.etapa === "CI" && result.status === "sucesso" ? "aprovado"
    : result?.ci === "pendente" || result?.ci === "reprovado" ? result.ci : "não confirmado";
  const prNumber = result?.pr?.match(/\/pull\/(\d+)\/?(?:[?#]|$)/)?.[1];
  const observedAt = execution.summary?.lastObservationAt ?? null;
  const observationTime = typeof observedAt === "string" ? Date.parse(observedAt) : NaN;
  const age = Number.isFinite(now) && Number.isFinite(observationTime) && now >= observationTime ? Math.floor((now - observationTime) / 1000) : null;
  const lastEvent = events.filter((event) => event.etapa).at(-1);
  const taskView = deriveTasks(events, result, { running, unconfirmed });
  const consumoView = deriveConsumo(events);
  const timeline = [];
  for (const event of events) {
    if (event.tipo === "consumo") continue;
    const previous = timeline.at(-1);
    if (event.tipo === "observacao" && event.atividade === "shell" && previous?.shell && previous.events[0].rodada === event.rodada) previous.events.push(event);
    else if (event.tipo === "observacao" && event.atividade === "shell") timeline.push({ shell: true, events: [event] });
    else timeline.push({ event });
  }
  const grouped = [];
  for (const item of timeline) {
    const completed = item.event?.estado === "concluída" || item.event?.atividade === "subagent" || item.shell;
    const previous = grouped.at(-1);
    if (completed && previous?.completed) previous.items.push(item);
    else if (completed) grouped.push({ completed: true, items: [item] });
    else grouped.push(item);
  }
  for (const [etapa, label] of [["publicação", "Publicação — não observada"], ["CI", "CI — não observado"]]) {
    if (!events.some((event) => event.etapa === etapa)) {
      const transition = execution.summary?.transitions?.[etapa];
      grouped.push({ missing: transition ? `${etapa}: ${transition.estado} — evidência do resumo, posição cronológica desconhecida` : label });
    }
  }
  const renderItem = (item, i) => {
    if (item.shell) return h("li", { key: i, className: "pb-4 pl-6" },
      h("details", null, h("summary", { className: "cursor-pointer text-zinc-200" }, `${item.events.length} ${item.events.length === 1 ? "chamada" : "chamadas"} shell concluída${item.events.length === 1 ? "" : "s"} — rodada ${item.events[0].rodada ?? "desconhecida"}`),
        h("ul", null, item.events.map((event, index) => h("li", { key: index }, `Recebido em ${event.recebido_em ?? "desconhecido"}`)))));
    if (item.missing) return h("li", { key: i, className: "pb-4 pl-6 text-zinc-400" }, `○ ${item.missing}`);
    const event = item.event;
    if (event.tipo === "observacao") return h("li", { key: i, className: "relative pb-4 pl-6 last:pb-0" },
      h("p", { className: "break-words text-zinc-100" }, `Agente ${event.agente} — chamada concluída; rodada ${event.rodada ?? "desconhecida"}; recebido em ${event.recebido_em ?? "desconhecido"}`));
    const [color, Icon] = styles[event.estado] ?? ["text-zinc-300", Circle];
    return h("li", { key: i, className: "relative pb-4 pl-6 last:pb-0" },
      h(Icon, { size: 16, className: `absolute -left-2 top-0.5 bg-[#191c22] ${color}`, "aria-hidden": true }),
      h("p", { className: "break-words text-zinc-100" }, `${stageLabel(event)}: `, h("span", { className: color }, event.estado)),
      current && event === lastEvent && event.etapa === current.etapa && event.estado === current.estado && event.rodada === current.rodada && event.task === current.task && h("p", { className: "mt-1 text-xs font-medium text-indigo-300" }, "Etapa atual"));
  };

  return h("section", { "aria-live": "polite", className: "min-w-0 overflow-hidden rounded-2xl border border-white/10 bg-[#191c22] text-sm shadow-lg" },
    h("header", { className: "flex flex-wrap items-center justify-between gap-3 border-b border-white/10 px-4 py-4 sm:px-5" },
      h("div", null,
        h("h2", { className: "font-semibold text-zinc-100" }, execution.title || "Acompanhamento da execução"),
        h("p", { className: "mt-1 text-xs text-zinc-400" }, running && unconfirmed ? "Encerramento não confirmado; nova demanda bloqueada até inspeção do host." : running ? (current ? `Etapa atual: ${stageLabel(current)}` : "Etapa atual não confirmada") : unconfirmed ? "Resultado não confirmado; o processo pode ainda estar ativo." : "Execução encerrada")),
      h("span", { className: `rounded-full px-3 py-1 text-xs font-semibold ${unconfirmed ? "bg-zinc-400/15 text-zinc-300" : running ? "bg-indigo-400/15 text-indigo-300" : result?.status === "falha" ? "bg-red-400/15 text-red-300" : result?.status === DECISION ? "bg-amber-400/15 text-amber-300" : "bg-emerald-400/15 text-emerald-300"}` }, `Execução ${status}`)),
    h("div", { className: "px-4 py-4 sm:px-5" },
      h("p", { className: "rounded-xl bg-white/5 px-3 py-2 text-xl font-semibold text-zinc-200" }, h(Clock3, { size: 15, className: "mr-2 inline text-zinc-400", "aria-hidden": true }), `Tempo decorrido: ${Math.floor(elapsedSeconds / 60)}min ${String(elapsedSeconds % 60).padStart(2, "0")}s`)),
    !running && !unconfirmed && h(EndedAt, { value: execution.endedAt }),
    h("p", { className: "px-4 pb-4 text-xs text-zinc-400" }, age === null ? "Última observação: desconhecida" : `Última observação recebida há ${age}s`),
    execution.persistenceError && h("p", { className: "px-4 pb-4 text-amber-300" }, "Não foi possível salvar o acompanhamento; ele pode ser perdido ao reiniciar."),
    id && h("div", { className: "break-all px-4 pb-4 text-zinc-200 sm:px-5" },
      "UUID dos relatórios: ", h("code", null, id), " ",
      h("button", { type: "button", "aria-label": "Copiar UUID", className: "text-indigo-300 underline",
        onClick: async () => {
          try { await navigator.clipboard.writeText(id); }
          catch { globalThis.alert?.("Não foi possível copiar. Selecione o UUID para copiá-lo manualmente."); }
        } }, "Copiar UUID")),
    execution.truncated && h("p", { className: "px-4 pb-4 text-amber-300" }, "Linha do tempo incompleta: limite de eventos atingido."),
    execution.truncated && Object.values(execution.summary?.failures ?? {}).map((failure, i) =>
      h("p", { key: i, className: "px-4 pb-2 text-red-300" }, `Falha registrada: ${stageLabel(failure)}: falhou`)),
    // E3-T4: títulos do plano são texto não confiável; somente texto puro.
    taskView && h("div", { className: "px-4 pb-4 sm:px-5" },
      h("h3", { className: "mb-3 text-xs font-semibold uppercase tracking-wide text-zinc-400" }, "Tasks"),
      h("ol", { className: "ml-5 list-decimal" }, taskView.tasks.map((task) =>
        h("li", { key: task.id, className: "whitespace-pre-wrap break-words text-zinc-100" },
          `${task.id}${task.titulo ? ` — ${task.titulo}` : ""}: ${task.estado}` +
            (task.etapa && task.estado !== "pendente" ? ` — etapa: ${task.etapa}` : "") +
            ` — correções: ${task.correcoes}` + (task.erro ? ` — erro: ${task.erro}` : ""),
          task.id === taskView.atual && h("span", { className: "ml-2 text-xs font-medium text-indigo-300" }, "Task atual"))))),
    // E3-T5: consumo informado pelo OpenCode, somente texto puro; sem custo.
    consumoView && h("div", { className: "px-4 pb-4 sm:px-5" },
      h("h3", { className: "mb-3 text-xs font-semibold uppercase tracking-wide text-zinc-400" }, "Consumo"),
      h("ul", { className: "ml-5 list-disc" }, consumoLines(consumoView).map((text, index) =>
        h("li", { key: index, className: "whitespace-pre-wrap break-words text-zinc-100" }, text))),
      h("p", { className: "mt-2 text-xs text-zinc-400" }, "Valores informados pelo OpenCode; n/d = não informado. O custo não é exibido.")),
    h("div", { className: "px-4 pb-4 sm:px-5" },
      h("h3", { className: "mb-3 text-xs font-semibold uppercase tracking-wide text-zinc-400" }, "Etapas"),
      h("ol", { className: "ml-2 border-l border-white/15" }, grouped.map((item, i) => item.completed
        ? h("li", { key: i, className: "pb-4 pl-6" }, h("details", { open: true },
          h("summary", { className: "cursor-pointer text-zinc-200" }, `${item.items.length} ${item.items.length === 1 ? "registro" : "registros"} de progresso e chamadas — Recolher`),
          h("ol", null, item.items.map(renderItem))))
        : renderItem(item, i)))),
    result && h("div", { className: "mx-4 mb-4 rounded-xl border border-white/10 bg-white/5 p-3 text-zinc-200 sm:mx-5" },
      h("p", { className: "break-words" }, `Resultado: ${result.status} — ${result.etapa}: ${result.motivo}`),
      // Texto não confiável do modelo: somente texto puro, sem markdown ou links.
      result.status === DECISION && typeof result.pergunta === "string" && h("p", { className: "mt-2 whitespace-pre-wrap break-words text-amber-200" }, `Pergunta: ${result.pergunta}`),
      result.status === DECISION && h("p", { className: "mt-2 text-xs text-zinc-400" }, result.pr ? "O PR não está pronto: não recebeu esta correção. Responda em uma nova demanda." : "Nada foi publicado. Responda em uma nova demanda."),
      // Plano do PM e motivo da revisão: texto não confiável, somente texto puro.
      Array.isArray(result.plano) && h("div", { className: "mt-2" },
        h("p", { className: "text-xs text-zinc-400" }, "Plano do PM (acompanhamento):"),
        h("ol", { className: "ml-5 list-decimal" }, result.plano.map((task) =>
          h("li", { key: task.id, className: "whitespace-pre-wrap break-words" }, `${task.id} — ${task.titulo}`)))),
      typeof result.parecer_motivo === "string" && h("p", { className: "mt-2 whitespace-pre-wrap break-words text-amber-200" }, `Motivo da revisão do plano: ${result.parecer_motivo}`),
      // E2-T3: modelo solicitado por papel e nível.
      Array.isArray(result.modelos) && h("div", { className: "mt-2" },
        h("p", { className: "text-xs text-zinc-400" }, "Modelos por papel:"),
        h("ul", { className: "ml-5 list-disc text-xs" }, result.modelos.map((item, index) =>
          h("li", { key: index, className: "break-words" }, modelLine(item)))))),
    h("footer", { className: "flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-white/10 px-4 py-3 text-xs text-zinc-300 sm:px-5" },
      h("span", null, `CI: ${ci}`),
      result?.pr && h("a", { className: "text-indigo-300 underline underline-offset-2", href: result.pr, target: "_blank", rel: "noreferrer" }, h(GitPullRequest, { size: 14, className: "mr-1 inline", "aria-hidden": true }), prNumber ? `Abrir PR #${prNumber}` : "Abrir PR"),
      result && h("span", null, "O merge depende de revisão humana."),
      h("button", { type: "button", "aria-label": "Exportar execução em Markdown", disabled: !canExportExecution(execution),
        className: "text-indigo-300 underline underline-offset-2 disabled:opacity-50",
        onClick: () => { if (canExportExecution(execution)) downloadMarkdown(executionMarkdown(execution), "execucao-pandorinha.md"); },
      }, "Exportar Markdown")));
}
