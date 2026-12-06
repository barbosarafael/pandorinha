// E3-T5: consumo de tokens por chamada ao OpenCode, derivado só dos eventos persistidos (fonte única).
// O host emite um evento `consumo` por chamada, com a soma dos `step_finish` observados. Ausente (sem
// evento), zero real e null (campo não informado) são distintos. O `cost` do OpenCode não é usado.
const ROLES = { pm: "PM", arquiteto: "Arquiteto", revisor_plano: "Revisor do plano", revisor_final: "Revisor final", desenvolvedor: "Desenvolvedor", correcao: "Correção" };
const COMPONENTS = [["entrada", "entrada"], ["saida", "saída"], ["reasoning", "reasoning"], ["cache_leitura", "cache lido"], ["cache_escrita", "cache escrito"]];
const count = (value) => Number.isSafeInteger(value) && value >= 0;
const sum = (a, b) => (a === null || b === null || !Number.isSafeInteger(a + b) ? null : a + b);

export function usage(value) {
  if (!value || value.tipo !== "consumo" || value.versao !== 1 || !Object.hasOwn(ROLES, value.papel) ||
      typeof value.modelo !== "string" || !/^[^\p{C}]{1,128}$/u.test(value.modelo) ||
      !(value.task === undefined || typeof value.task === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(value.task)) ||
      !(value.rodada === undefined || Number.isInteger(value.rodada) && value.rodada >= 0 && value.rodada <= 3) ||
      value.unidade !== "tokens" || value.origem !== "opencode:step_finish" ||
      !(Number.isSafeInteger(value.passos) && value.passos >= 1) || typeof value.completo !== "boolean" ||
      COMPONENTS.some(([key]) => !(value[key] === null || count(value[key])))) return null;
  return { tipo: "consumo", versao: 1, papel: value.papel, modelo: value.modelo,
    ...(value.task !== undefined ? { task: value.task } : {}), ...(value.rodada !== undefined ? { rodada: value.rodada } : {}),
    unidade: "tokens", origem: "opencode:step_finish", passos: value.passos,
    ...Object.fromEntries(COMPONENTS.map(([key]) => [key, value[key]])), completo: value.completo };
}

export function deriveConsumo(events) {
  const groups = new Map();
  for (const event of events) {
    if (event.tipo !== "consumo") continue;
    const key = JSON.stringify([event.papel, event.task ?? null, event.rodada ?? null, event.modelo]);
    const group = groups.get(key) ?? { papel: event.papel, task: event.task ?? null, rodada: event.rodada ?? null, modelo: event.modelo,
      chamadas: 0, passos: 0, completo: true, ...Object.fromEntries(COMPONENTS.map(([name]) => [name, 0])) };
    group.chamadas += 1;
    group.passos += event.passos;
    group.completo &&= event.completo;
    for (const [name] of COMPONENTS) group[name] = sum(group[name], event[name]);
    groups.set(key, group);
  }
  if (!groups.size) return null;
  // Soma nossa, sem cache; só quando nada é parcial.
  return { groups: [...groups.values()].map((group) => ({ ...group,
    total: group.completo ? sum(sum(group.entrada, group.saida), group.reasoning) : null })) };
}

export function consumoLines(view) {
  return view.groups.map((group) => {
    const who = ROLES[group.papel] + (group.task ? ` ${group.task}` : "") + (group.rodada ? `, rodada ${group.rodada}` : "");
    const parts = COMPONENTS.map(([name, label]) => `${label} ${group[name] ?? "n/d"}`).join(", ");
    return `${who}: ${group.modelo} — ${parts} — ${group.passos} ${group.passos === 1 ? "passo" : "passos"}` +
      (group.completo ? "" : " — parcial") +
      (group.total === null ? " — total indisponível (dados parciais)" : ` — total (soma calculada: entrada + saída + reasoning, sem cache): ${group.total}`);
  });
}
