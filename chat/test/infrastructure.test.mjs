import { test } from "node:test";
import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { createExecution } from "../lib/execution.mjs";
import { createExecutionStore, validateCard } from "../lib/execution-store.mjs";
import infrastructureMessages from "../lib/infrastructure-messages.json" with { type: "json" };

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
  ["INFRA_DOCKER_EXEC_DENIED", "O host negou a execução do comando Docker."],
  ["VALIDATION_CLEANUP_FAILED", "Não foi possível remover o contêiner de validação; é necessária inspeção do host."],
  ["UNKNOWN_SECRET", "A etapa não foi concluída; causa não identificada."],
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
          status: "falha", etapa: "execução", codigo, motivo: "SECRET",
          rodadas_correcao: 0, falhas: ["SECRET"], stderr: "SECRET",
        }),
      });
      await execution.start(codigo, { demand: "teste", title: "Teste", approved: true, kind: "implementacao" });
      child.emit("close", 1);
      await done;
      const live = execution.get(codigo);
      assert.equal(live.result.motivo, expected);
      assert.equal(live.result.etapa, "execução");
      assert.equal(live.result.codigo, Object.hasOwn(infrastructureMessages, codigo) ? codigo : undefined);
      assert.equal(live.result.rodadas_correcao, 0);
      assert.equal(live.persistenceError, undefined);
      const restored = await createExecution({ store }).get(codigo);
      assert.deepEqual(restored.result, live.result);
      assert.ok(!JSON.stringify(restored).includes("SECRET"));
      if (live.result.codigo) {
        for (const invalid of ["SECRET", [codigo]]) {
          assert.throws(() => validateCard({ ...live, result: { ...live.result, codigo: invalid } }), /corrompido/);
        }
        assert.throws(() => validateCard({
          ...live, result: { ...live.result, motivo: "A etapa não foi concluída." },
        }), /corrompido/);
        const correction = validateCard({
          ...live, result: { ...live.result, etapa: "correção", rodadas_correcao: 1 },
        });
        assert.equal(correction.result.etapa, "correção");
        const legacy = { ...live.result };
        delete legacy.codigo;
        assert.equal(validateCard({ ...live, result: legacy }).result.codigo, undefined);
      }
    }
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
