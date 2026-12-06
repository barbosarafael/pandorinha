import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { createExecution } from "../lib/execution.mjs";

test("valida título e transmite exatamente o aprovado, inclusive iniciado por hífen", async () => {
  let invocation;
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  const execution = createExecution({
    spawn: (...args) => { invocation = args; return child; },
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
  });
  for (const title of [undefined, "", "  ", "x".repeat(81), "a\nb", "a\rb", "a\0b"]) {
    await assert.rejects(execution.start("s", { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title, approved: true, kind: "implementacao" }), /título/i);
  }
  await execution.start("s", { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title: "- Título aprovado ", approved: true, kind: "implementacao" });
  assert.ok(invocation[1].includes("--title=- Título aprovado "));
});

test("validação operacional ou tipo ausente não inicia preparação nem E08", async () => {
  let calls = 0;
  const execution = createExecution({
    prepare: async () => { calls++; throw new Error("não deve preparar"); },
    spawn: () => { calls++; throw new Error("não deve iniciar"); },
  });
  for (const kind of [undefined, "validacao", "outro"]) {
    await assert.rejects(execution.start("s", { resultado: "Verificar operação", fora_escopo: "Nada", criterios: "Ok", approved: true, kind }), /validaç|tipo/i);
  }
  assert.equal(calls, 0);
  assert.equal(execution.get("s"), null);
});

test("motivos reconhecidos são fixos e dados livres ou códigos desconhecidos não vazam", async () => {
  const cases = [
    ["LOCAL_CHANGES", "Existem alterações locais na cópia de base."],
    ["BASE_AHEAD_OR_DIVERGED", "A base local está à frente ou divergente da base remota."],
    ["REMOTE_BASE_FETCH_FAILED", "Não foi possível buscar a base remota."],
    ["REMOTE_BASE_CONFIRM_FAILED", "Não foi possível confirmar a base remota."],
    ["CI_TIMEOUT", "O CI não foi concluído dentro do tempo limite."],
    ["CI_UNCONFIRMED", "O CI não foi confirmado: não foi possível consultar os checks."],
    ["segredo-desconhecido", "A etapa não foi concluída."],
    [undefined, "A etapa não foi concluída."],
    ["toString", "A etapa não foi concluída."],
  ];
  for (const [codigo, motivo] of cases) {
    const child = new EventEmitter();
    child.stdout = new PassThrough();
    child.stderr = new PassThrough();
    const execution = createExecution({
      spawn: () => child,
      prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
      readResult: async () => ({ status: "falha", etapa: "preparação", codigo, motivo: "segredo", falhas: ["segredo"] }),
    });
    await execution.start("s", { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title: "Teste", approved: true, kind: "implementacao" });
    child.emit("close", 1);
    await new Promise((resolve) => setImmediate(resolve));
    const result = execution.get("s").result;
    assert.equal(result.motivo, motivo);
    assert.ok(!JSON.stringify(result).includes("segredo"));
    assert.equal(result.codigo, undefined);
  }
});

test("a demanda aprovada aciona somente o E08 com argumentos controlados e mostra progresso real", async () => {
  let invocation;
  let approvedText;
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  const execution = createExecution({
    root: "/projeto",
    spawn: (...args) => { invocation = args; return child; },
    prepare: async (text) => { approvedText = text; return { demand: "/tmp/demanda", result: "/tmp/resultado", cleanup: async () => {} }; },
    readResult: async () => ({ status: "sucesso", etapa: "CI", motivo: "checks concluídos", pr: "https://github.com/barbosarafael/pandorinha/pull/99" }),
  });
  await assert.rejects(execution.start("sessão", { resultado: "teste", fora_escopo: "Nada", criterios: "Ok" }), /aprovação/);
  await execution.start("sessão", { resultado: "  Uma demanda real\n", fora_escopo: "Nada", criterios: "Ok", title: "Demanda real", approved: true, kind: "implementacao" });
  assert.equal(approvedText, "## Resultado esperado\nUma demanda real\n\n## Fora do escopo\nNada\n\n## Critérios de aceite\nC1. Ok");
  assert.ok(invocation[1].includes("--criteria-count=1"));
  assert.equal(execution.get("sessão").demand, approvedText);
  assert.equal(invocation[0], "python3");
  assert.equal(invocation[1][0], "/projeto/scripts/run_e08.py");
  assert.equal(invocation[2].shell, false);
  const id = invocation[1][invocation[1].indexOf("--branch") + 1].replace(/^chat\/demanda-/, "");
  assert.match(id, /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/);
  assert.equal(execution.get("sessão").id, id);
  assert.ok(!invocation[1].includes("Uma demanda real"));
  await assert.rejects(execution.start("outra", { resultado: "outra", fora_escopo: "Nada", criterios: "Ok", title: "Outra", approved: true, kind: "implementacao" }), /andamento/);
  child.stdout.write('PANDORINHA_EVENT {"etapa":"execução","estado":"iniciada"}\n');
  assert.equal(execution.get("sessão").events.at(-1).etapa, "execução");
  assert.equal(execution.get("outra"), null);
  child.emit("close", 0);
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(execution.get("sessão").result.pr, "https://github.com/barbosarafael/pandorinha/pull/99");
  assert.equal(execution.get("sessão").running, false);
  assert.equal(execution.get("sessão").id, id);
});

test("falha de processo é apresentada sem inventar sucesso ou CI", async () => {
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  const execution = createExecution({
    root: "/projeto", spawn: () => child,
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    readResult: async () => { throw new Error("sem resultado"); },
  });
  await execution.start("sessão", { resultado: "Demanda", fora_escopo: "Nada", criterios: "Ok", title: "Demanda", approved: true, kind: "implementacao" });
  child.emit("close", 1);
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(execution.get("sessão").result.status, "falha");
  assert.notEqual(execution.get("sessão").result.etapa, "CI aprovado");
});

test("saída divergente impede confirmação de sucesso", async () => {
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  const execution = createExecution({
    root: "/projeto", spawn: () => child,
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    readResult: async () => ({ status: "sucesso", etapa: "CI", motivo: "checks concluídos" }),
  });
  await execution.start("sessão", { resultado: "Demanda", fora_escopo: "Nada", criterios: "Ok", title: "Demanda", approved: true, kind: "implementacao" });
  child.emit("close", 1);
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(execution.get("sessão").result.status, "falha");
  assert.equal(execution.get("sessão").result.etapa, "CI");
});

test("guarda eventos estruturados, rodadas e duração sem copiar dados livres", async () => {
  let now = 1000;
  const child = new EventEmitter();
  child.stdout = new PassThrough();
  child.stderr = new PassThrough();
  const execution = createExecution({
    now: () => now, spawn: () => child,
    prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
    readResult: async () => ({ status: "falha", etapa: "CI", motivo: "texto livre secreto", rodadas_correcao: 1, agente: "aviso de outro fluxo" }),
  });
  await execution.start("s", { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title: "Teste", approved: true, kind: "implementacao" });
  assert.deepEqual(execution.get("s").events, []);
  now = 3500;
  child.stdout.write('PANDORINHA_EVENT {"tipo":"observacao","versao":1,"atividade":"shell","estado":"concluida","execucao_id":"f6a183f6-6a50-423c-9bcb-a8d4fbb2fd77","atividade_id":"50f2d2ed-6f4f-44b3-8326-b0d577d8d8fd","recebido_em":"2026-12-03T12:00:00Z","rodada":0}\n');
  child.stdout.write('PANDORINHA_EVENT {"etapa":"execução","estado":"iniciada","texto":"segredo"}\n');
  child.stdout.write('PANDORINHA_EVENT {"etapa":"execução","estado":"falhou"}\n');
  child.stdout.write('PANDORINHA_EVENT {"etapa":"correção","estado":"iniciada","rodada":1}\n');
  child.stdout.write('PANDORINHA_EVENT {"etapa":"correção","estado":"concluída","rodada":1}\n');
  assert.equal(execution.get("s").elapsedMs, 2500);
  assert.deepEqual(execution.get("s").events, [
    { etapa: "execução", estado: "iniciada" },
    { etapa: "execução", estado: "falhou" },
    { etapa: "correção", estado: "iniciada", rodada: 1 },
    { etapa: "correção", estado: "concluída", rodada: 1 },
  ]);
  now = 5000;
  child.emit("close", 1);
  await new Promise((resolve) => setImmediate(resolve));
  now = 9000;
  assert.equal(execution.get("s").elapsedMs, 4000);
  assert.equal(execution.get("s").result.rodadas_correcao, 1);
  assert.ok(!JSON.stringify(execution.get("s")).includes("secreto"));
  assert.equal(execution.get("s").result.agente, undefined);
});

test("demanda incompleta ou no formato antigo não inicia processo nem prepara arquivos", async () => {
  let calls = 0;
  const execution = createExecution({
    spawn: () => { calls++; throw new Error("não deveria"); },
    prepare: async () => { calls++; throw new Error("não deveria"); },
  });
  const base = { resultado: "R", fora_escopo: "F", criterios: "C", title: "Teste", approved: true, kind: "implementacao" };
  for (const field of ["resultado", "fora_escopo", "criterios"]) {
    for (const value of [undefined, "", "   \n", 3]) {
      await assert.rejects(execution.start("s", { ...base, [field]: value }), /incompleta/i);
    }
  }
  await assert.rejects(execution.start("s", { demand: "texto livre", title: "Teste", approved: true, kind: "implementacao" }), /incompleta/i);
  await assert.rejects(execution.start("s", { ...base, demand: "texto livre" }), /incompleta|formato/i);
  await assert.rejects(execution.start("s", { ...base, resultado: "x".repeat(20000) }), /demanda/i);
  assert.equal(calls, 0);
  assert.equal(execution.get("s"), null);
});

test("E4-T2: o estado do CI do resultado é preservado só quando está na lista fechada", async () => {
  const pr = "https://github.com/barbosarafael/pandorinha/pull/7";
  for (const [ci, expected] of [["aprovado", "aprovado"], ["pendente", "pendente"], ["reprovado", "reprovado"],
    ["nao_confirmado", "nao_confirmado"], ["qualquer", undefined], [1, undefined], [undefined, undefined]]) {
    const child = new EventEmitter();
    child.stdout = new PassThrough();
    child.stderr = new PassThrough();
    const execution = createExecution({
      spawn: () => child,
      prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => {} }),
      readResult: async () => ({ status: "falha", etapa: "CI", motivo: "x", pr, ...(ci === undefined ? {} : { ci }) }),
    });
    await execution.start("s", { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title: "T", approved: true, kind: "implementacao" });
    child.emit("close", 1);
    await new Promise((resolve) => setImmediate(resolve));
    assert.equal(execution.get("s").result.ci, expected, String(ci));
    assert.equal(execution.get("s").result.pr, pr);
  }
});
