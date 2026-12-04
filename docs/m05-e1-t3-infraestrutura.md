# E1-T3 — Infraestrutura durante a execução

Escopo: distinguir somente evidência do host posterior ao preflight, sem
novas sondagens, contêineres ou dependências. A hipótese crítica é que um
erro de saída do contêiner não comprova sua causa.

## Fronteira de classificação

| Código | Evidência |
| --- | --- |
| `INFRA_DOCKER_MISSING` (reutilizado) | `FileNotFoundError` ao iniciar o comando Docker no host. |
| `INFRA_DOCKER_EXEC_DENIED` | `PermissionError` ao iniciar o comando Docker no host. |
| `VALIDATION_CLEANUP_FAILED` (reutilizado) | O caminho existente de limpeza da validação retorna erro ou lança exceção; a remoção não foi confirmada. Não classifica a causa do timeout. |

Os dois erros de inicialização são tratados na execução OpenCode, consulta
da sessão e execução das validações. Erros da captura de saída não são erros
de inicialização do Docker.

Timeout, retorno 125/126/127, relatório ausente/inválido, sessão indisponível
e mensagens livres não comprovam infraestrutura. Não se infere queda do daemon,
falha de rede ou indisponibilidade do provedor. Falhas de implementação,
revisão, testes e CI mantêm os caminhos existentes. Sem código reconhecido,
o chat informa causa não identificada.

## Garantias e testes

| Garantia | Evidência automatizada |
| --- | --- |
| Após preflight aprovado, falha comprovada encerra sem helper de correção, nova chamada à IA, publicação ou CI. Contador inicial permanece zero. | `tests/test_e1t3_infrastructure.py` |
| Falha em validação registra `testes`; falha durante correção preserva a rodada já iniciada e não inicia outra. | Mesmo arquivo |
| Retorno desconhecido, relatório ausente, timeout e erro de captura não recebem classificação de infraestrutura. | Mesmo arquivo |
| Código allowlistado, mensagem fixa, etapa e contador sobrevivem ao reinício; campos livres e códigos malformados não passam. Snapshots legados continuam aceitos. | `chat/test/infrastructure.test.mjs`, `chat/test/execution.test.mjs` |
| Cartão mostra código seguro sem alterar resultados legados. | `chat/test/execution-card.test.mjs` |

Complexidade adicionada: um wrapper restrito a três pontos de inicialização
do Docker e um campo opcional allowlistado no contrato persistido. Isso evita
inferências sobre logs e mantém o diagnóstico visível após reinício.

## Evidência TDD e validação local

Jornadas derivadas da E1-T3 e do pedido aprovado, com plano, arquitetura e
revisão antecipada sequenciais.

- RED `4e413a3`: alvo Python com 7 testes, 6 falhas e 4 erros de subteste;
  alvos Node com 21 testes e 3 falhas pelos comportamentos ausentes.
- GREEN `0c07384`: mesmos alvos, 7/7 Python e 21/21 Node.
- RED `719d355`: 8 testes Node, 2 falhas comprovando coerção de código array.
- GREEN `4de3364`: mesmos 8/8 Node; alvo Python 7/7, agora exercitando
  validação e limpeza reais do fluxo com subprocessos simulados.
- Sequência completa: `python3 -m unittest discover -s tests` (123/123),
  `cd chat && npm ci` (zero vulnerabilidades reportadas), `npm test`
  (102/102), `npm run build` (inclui TypeScript), `cd ..` e
  `git diff --check`: todos passaram.

Limites: testes simulam falhas nos limites de subprocesso; não interrompem
Docker real nem chamam provedor de IA. Não foi exigida medição de cobertura.
Aceite local não confirma CI remoto, revisão humana ou merge.
