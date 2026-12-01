# M01 E03 — evidências parciais

**Estado: aceite funcional pendente.** Esta execução não comprova correção
de um achado de revisão, isolamento completo ou reversão da integração.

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

## Pendências para aceite

1. Exercitar `/tdd` e `/code-review` na sessão do projeto, incluindo uma
   correção de achado real e teste posterior, sem flexibilizar permissões.
2. Verificar uma configuração ou recurso inválido, precedência e isolamento
   em ambiente autorizado; demonstrar a reversão da integração sem afetar
   dados ou configurações alheias.
3. Consolidar métricas completas, caso disponíveis, e obter revisão e merge
   humanos do PR de E03. Não iniciar E04 antes desse aceite.
