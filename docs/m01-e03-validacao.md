# M01 E03 — evidências parciais

**Estado: aceite parcial das evidências funcionais; PR #3 mergeado.** Esta
execução não comprova correção de um achado de revisão,
isolamento completo ou reversão da integração.

## Ambiente e escopo

- Base: `main` após merge do PR #2, commit
  `ca6261a92592250a0d1db020b4a85d426225d0dd`; branch de evidências
  `test/m01-e03-validacao`.
- OpenCode: executável e serviço reportaram `2.4.3`. Uma nova sessão foi
  iniciada na raiz do Pandorinha usando o serviço compartilhado.
- ECC incorporado: versão declarada `2.2.3`, commit de referência
  `4adeee6732a12d1540f49a4d50a38ce8c97f9a53`. Dez hashes dos arquivos
  locais coincidiram com os hashes de destino em `.opencode/ECC-PROVENANCE.md`;
  a origem externa não foi consultada nesta execução.
- O serviço também descobre configurações e recursos globais. As skills
  efetivamente carregadas abaixo informaram seus diretórios locais no
  Pandorinha; a configuração efetiva dos agentes continha os prompts locais.
  Isso não demonstra ausência de influência de outras configurações.
- A demanda de paridade foi exercitada em `.e03-probe/`, sem adotar Python
  como stack do produto. Não foram incorporados componentes externos.

## Resultados

| Verificação | Resultado e evidência |
| --- | --- |
| Agentes | A API de agentes listou `planner`, `architect`, `tdd-guide` e `code-reviewer`, com prompts correspondentes aos arquivos locais. Os quatro foram chamados na sessão de validação. |
| Skills | `tdd-workflow` e `verification-loop` foram carregadas; ambos os retornos apontaram para `.opencode/skills/` no Pandorinha. |
| Comandos | A API de comandos listou `/plan`, `/tdd` e `/code-review`. `/plan` foi invocado e retornou um plano. `/tdd` e `/code-review` foram listados, mas não invocados: suas jornadas não estão comprovadas. |
| Comunicação | `planner` e `architect` receberam `AZUL-PANDORINHA-731`, ambos devolveram o marcador e o agente primário sintetizou suas recomendações. |
| RED | `python3 -m unittest discover -s .e03-probe -v` executou dois testes e retornou código 1 com `ModuleNotFoundError: No module named 'paridade'`, a implementação ainda ausente. |
| GREEN | O mesmo comando, após implementação, executou dois testes com `OK` e código 0. Não foi medida cobertura. |
| Revisão | O `code-reviewer` leu os dois arquivos do experimento e não relatou achados concretos; não executou shell nem inspecionou diffs nessa revisão. |
| Correção | **Não demonstrada:** não houve achado de revisão para corrigir; nenhum defeito foi introduzido artificialmente. |
| Permissões | A edição pelo `tdd-guide` e os comandos de teste exigiram aprovação. A edição não estava disponível ao `planner`. Uma leitura de caminho externo gerou solicitação `external_directory`, rejeitada sem acesso. Estes casos não provam isolamento completo. |
| Falha controlada | A leitura de caminho externo foi rejeitada. Configuração ou recurso inválido ainda não foi testado. |
| Reversão | Os dois arquivos e os dois bytecodes gerados pelo experimento foram removidos pontualmente; a árvore Git voltou ao estado anterior ao experimento. **A reversão da integração ECC não foi exercitada.** |

O fluxo de implementação foi conduzido pelo `tdd-guide`, não pelo `build`
primário como previsto para `/tdd`. O cliente não interativo inicialmente
rejeitou a solicitação de edição. A retomada via API manteve pedidos pendentes,
respondidos individualmente com `once`; nenhuma regra permanente foi salva
por essas respostas. O subagente solicitou criar a implementação antes da
pausa solicitada, mas a edição só ocorreu após aprovação.

## Métricas e limites

- Tempo observado da validação até esta coleta: **12 min 49 s**
  (`2026-12-01 00:17:42` a `00:30:31` UTC); inclui espera humana e não
  inclui publicação do PR.
- Tokens observados na primeira página de mensagens das cinco sessões
  identificadas: entrada `79.170`, saída `3.989`, raciocínio `569` e
  leitura de cache `547.840`. São contagens parciais por paginação, não um
  total consolidado nem uma soma de categorias independentes.
- Intervenções humanas identificadas: **5 decisões** — escolha do caminho
  interativo e quatro aprovações pontuais (teste, RED, implementação, GREEN);
  houve ainda comunicação humana sobre o bloqueio e uma consulta sobre
  autorização de comandos Git.
- Nenhuma cobertura, teste de isolamento completo ou reversão da integração
  foi executado. Checkpoints TDD em Git não foram criados para o experimento
  descartável; o RED/GREEN acima não demonstra conformidade integral com a
  skill.

## Pendências não verificadas

1. Demonstrar correção de achado real da revisão e teste posterior.
2. Verificar uma configuração ou recurso inválido, precedência e isolamento
   em ambiente autorizado; demonstrar a reversão da integração sem afetar
   dados ou configurações alheias.
3. Consolidar métricas completas, caso disponíveis. As pendências foram
   transferidas ao M02; o PR de E03 foi mergeado e E04 está em revisão.

## Complemento — permissões e comandos

- Na experiência posteriormente revertida, `opencode.json` permitia o comando exato
  `python3 -m unittest discover -s tests -v`, mantendo `ask` para outros
  comandos de shell e diretórios externos. O `tdd-guide` herda a política
  compartilhada; planner, architect e code-reviewer continuavam com edição
  negada. Testes executam código com os privilégios do usuário: esta regra
  pressupõe ambiente controlado e testes confiáveis, não é sandbox.
- Para a alteração de permissões, o teste de configuração falhou por ausência
  da regra (RED, `41a4844`) e passou com a regra (GREEN, `eea9ae7`), usando
  o comando exato acima. A jornada foi derivada da solicitação atual. O teste
  verifica conteúdo estático, não a política efetiva nem sua precedência.
- `/tdd` foi invocado via API e adicionou teste de regressão para as regras
  de edição dos agentes de revisão e planejamento; executou dois testes com
  sucesso. Não houve RED desse teste adicional porque o comportamento já
  existia. A cobertura não foi medida.
- `/code-review` foi invocado via API e bloqueou a aprovação: sinalizou
  execução de código dos testes com privilégios do usuário e ausência de
  verificação de ordem e política efetiva. Também apontou falta de teste para
  a negação de edição do architect. A revisão ficou incompleta: os comandos
  Git do revisor exigiam aprovação e foram recusados, logo ele leu os arquivos,
  mas não inspecionou os diffs. As validações anteriores não foram repetidas.
- Ainda faltam comprovação de permissões efetivas em sessão isolada, cobertura
  de segurança, configuração inválida e reversão da integração.
  As regras globais e de agente podem alterar o resultado efetivo.

## Encerramento parcial

Por decisão do usuário, as tentativas de correção do E03 foram encerradas. A
regra de execução automática e a alteração das permissões do `tdd-guide` foram
revertidas; os testes associados foram removidos. Os resultados acima são
históricos e não descrevem a configuração atual. Autonomia, permissões,
isolamento e reversão foram transferidos ao M02 no roadmap. Nenhuma validação
adicional foi executada nessa decisão. Posteriormente, o PR #3 foi mergeado;
esse merge não altera os limites das evidências.
