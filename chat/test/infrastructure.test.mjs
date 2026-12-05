import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { createExecution } from "../lib/execution.mjs";
import { createExecutionStore } from "../lib/execution-store.mjs";

const cases = [
  ["INFRA_DOCKER_MISSING", "O comando Docker não está disponível no host."],
  ["INFRA_DOCKER_UNAVAILABLE", "Não foi possível acessar o daemon Docker."],
  ["INFRA_IMAGE_UNAVAILABLE", "Não foi possível verificar a imagem Docker da implementação."],
  ["INFRA_VOLUME_UNAVAILABLE", "Não foi possível verificar o volume de dados do OpenCode."],
  ["INFRA_VOLUME_UNVERIFIED", "O volume de dados não pôde ser verificado no layout local suportado."],
  ["INFRA_CLI_MISSING", "O executável OpenCode não foi encontrado na imagem Docker."],
  ["INFRA_CONFIG_UNAVAILABLE", "A configuração do OpenCode está ausente, vazia ou ilegível na imagem."],
  ["INFRA_DATA_UNAVAILABLE", "O banco de dados do OpenCode está ausente, vazio ou ilegível no volume."],
  ["INFRA_PROBE_FAILED", "Não foi possível executar a verificação de infraestrutura no contêiner."],
  ["INFRA_TIMEOUT", "A verificação de infraestrutura excedeu o tempo limite."],
  ["INFRA_CLEANUP_UNCONFIRMED", "Não foi possível confirmar a remoção do contêiner de verificação; é necessária inspeção do host."],
  ["INFRA_INSTALL_FAILED", "Não foi possível instalar as dependências da base antes do desenvolvedor."],
  ["OPENCODE_TIMEOUT", "A execução do OpenCode excedeu o tempo limite e foi encerrada."],
  ["OPENCODE_STOP_UNCONFIRMED", "Não foi possível confirmar o encerramento do contêiner do OpenCode; é necessária inspeção do host."],
  ["OPENCODE_RUN_FAILED", "O OpenCode encerrou com erro; a causa não foi confirmada (pode ser indisponibilidade do provedor). Nenhuma correção foi solicitada."],
  ["OPENCODE_REPORT_INVALID", "A execução terminou sem relatório válido; o resultado é inconclusivo. Nenhuma correção foi solicitada."],
  ["OPENCODE_EXECUTION_FAILED", "A implementação relatou impedimento de ambiente, provedor ou ferramenta. Nenhuma correção foi solicitada."],
  ["VALIDATION_TIMEOUT", "Uma validação excedeu o tempo limite de 600 segundos. Nenhuma correção foi solicitada."],
  ["VALIDATION_EXECUTION_FAILED", "Não foi possível executar ou capturar uma validação. Nenhuma correção foi solicitada."],
  ["VALIDATION_INSTALL_FAILED", "A instalação de dependências falhou sem alteração nos arquivos de pacote. Nenhuma correção foi solicitada."],
  ["EXECUTION_TERMINATED", "A execução foi interrompida por solicitação de encerramento; a etapa em andamento, inclusive publicação, não foi confirmada."],
  ["UNKNOWN_SECRET", "A etapa não foi concluída."],
];

test("falhas de infraestrutura são específicas, seguras e preservadas após reinício", async () => {
  const dir = await mkdtemp(path.join(tmpdir(), "pandorinha-infra-test-"));
  try {
    const store = createExecutionStore(dir);
    for (const [codigo, expected] of cases) {
      let finished;
      const done = new Promise((resolve) => { finished = resolve; });
      const child = new EventEmitter();
      child.stdout = new PassThrough();
      child.stderr = new PassThrough();
      const execution = createExecution({
        store, spawn: () => child,
        prepare: async () => ({ demand: "/tmp/d", result: "/tmp/r", cleanup: async () => { finished(); } }),
        readResult: async () => ({
          status: "falha", etapa: "preparação", codigo, motivo: "SECRET",
          rodadas_correcao: 0, falhas: ["SECRET"], stderr: "SECRET",
        }),
      });
      await execution.start(codigo, { resultado: "teste", fora_escopo: "Nada", criterios: "Ok", title: "Teste", approved: true, kind: "implementacao" });
      child.emit("close", 1);
      await done;
      const live = execution.get(codigo);
      assert.equal(live.result.motivo, expected);
      assert.equal(live.result.rodadas_correcao, 0);
      assert.equal(live.persistenceError, undefined);
      const restored = await createExecution({ store }).get(codigo);
      assert.deepEqual(restored.result, live.result);
      assert.ok(!JSON.stringify(restored).includes("SECRET"));
    }
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
