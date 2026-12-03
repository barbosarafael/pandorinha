# Pandorinha — roadmap

O Pandorinha pretende ser um assistente pessoal com agentes autônomos, priorizando
recursos existentes do ECC e do OpenCode.

| Marco | Objetivo | Estado |
| --- | --- | --- |
| M01 — Fundação | Planejar, integrar e validar o uso seletivo de ECC no OpenCode. | Encerrado com ressalvas do E03; E04 mergeado no PR #4 |
| M02 — Entrega autônoma | Entregar um PR funcional, com CI aprovado e zero intervenções humanas intermediárias. | Encerrado com ressalvas; E07 mergeado no PR #7 |
| M03 — Confiabilidade | Tornar o fluxo reutilizável, tratar falhas e comprovar autonomia em demandas reais. | Encerrado com ressalvas; E08–E10 publicados |
| M04 — Assistente pessoal | Disponibilizar um assistente pessoal por chat. | Encerrado funcionalmente com ressalvas; E13 validado no PR #41 |
| M05 — Rastreabilidade operacional | Acompanhar tarefas, falhas, correções e resultados de uma execução. | Não iniciado |
| M06 — Eficiência operacional | Medir e otimizar o fluxo sem comprometer os gates. | Não iniciado |
| M07 — Autonomia confiável | Comprovar entregas consecutivas pelo Chat. | Não iniciado |
| M08 — Gestão de projetos | Conduzir roadmaps e projetos pelo Chat. | Não iniciado |
| M09 — Experiência cotidiana | Tornar o uso cotidiano claro e confiável, sem depender do terminal. | Não iniciado |

## M01 — Fundação

### Decisões técnicas

- **Referência ECC:** repositório `https://github.com/affaan-m/ECC`, versão
  `2.2.3`, commit `4adeee6732a12d1540f49a4d50a38ce8c97f9a53`.
  A versão identifica o conteúdo do checkout inspecionado, não garante que
  esse commit corresponda à tag `v2.2.3` (ele está depois dela).
  OpenCode `v2.4.3` é a versão do executável observada; a versão efetiva do
  serviço será verificada no E03.
- **Distribuição:** no E02, incorporar ao próprio Pandorinha apenas o conjunto
  necessário de arquivos existentes do ECC, com origem, versão, commit,
  destinos, hashes de origem e eventuais adaptações identificados. Preservar
  a licença e os avisos aplicáveis. Assim, o uso cotidiano não dependerá de um checkout vizinho,
  branch móvel ou download de conteúdo não fixado. Mapear também arquivos
  auxiliares necessários; não incorporar o ECC inteiro.
- **Seleção inicial a validar no E02:** prompts dos agentes `planner`,
  `architect`, `tdd-guide` e `code-reviewer` em
  `.opencode/prompts/agents/`; skills `tdd-workflow` e `verification-loop`
  em `skills/`; comandos `/plan`, `/tdd` e `/code-review` em
  `.opencode/commands/`. O agente primário nativo `build` realiza a
  implementação. Acrescentar recursos existentes somente com justificativa,
  revisão e referência à mesma revisão ECC; não criar agentes ou comandos
  próprios. A seleção é um objetivo, não uma afirmação de compatibilidade.
- **OpenCode:** configuração de projeto, sem alterações globais como
  pré-requisito. Adaptar apenas o necessário para o formato V2 e registrar
  diferenças em relação à origem. Configurações globais, de diretórios
  ancestrais e políticas podem ser combinadas e precisam ser consideradas na
  validação; configuração local, por si só, não prova isolamento completo.
  Revisar permissões de shell dos agentes e comandos antes do uso. Em especial,
  blocos de shell nos comandos do OpenCode são executados fora do fluxo de
  permissões das ferramentas; não incorporar blocos não revisados. O comando
  ECC `/tdd` contém pressupostos de TypeScript que devem ser adaptados.
- **Orquestração:** o agente primário delega diretamente aos agentes existentes
  e reúne os resultados. Não criar orquestrador. O `/orchestrate` do ECC não
  é requisito: seu fluxo aninhado precisa de validação específica na versão
  efetiva do OpenCode.
- **Fora do escopo:** plugin ECC, instalação global, novos agentes,
  orquestradores, interfaces e bancos. Hooks e lembretes não substituem
  permissões nativas. A disponibilidade de skills, agentes e comandos precisa
  ser verificada independentemente do plugin.
- **Atualização:** alterar a referência ECC somente de forma deliberada,
  revisando a procedência, a licença, as mudanças e adaptações do subconjunto;
  repetir as verificações do E03 e registrar o novo commit no mesmo PR da
  atualização. A reversão volta o subconjunto e sua referência versionados a
  uma revisão anterior, sem descartar alterações alheias.

### E01 — Planejamento técnico

**Entrega:** este roadmap, incluindo decisões, tarefas, critérios e riscos.

- [x] Investigar opções nativas ECC/OpenCode e definir estratégia mínima.
- [x] Fixar versão e commit ECC de referência e selecionar candidatos.
- [x] Definir validação de planejamento, implementação, revisão e testes.
- [x] Registrar os cinco marcos, com M02–M05 ainda a definir.
- [x] Revisar esta entrega em PR próprio e obter merge humano (PR #1).

**Aceite:** as decisões têm origem verificável; E02–E04 possuem entregas e
critérios verificáveis; nenhum componente de integração é instalado no E01;
o PR é revisado e mergeado por humano.

### E02 — Integração

**Entrega:** configuração e subconjunto ECC selecionado, versionados no
Pandorinha, sem depender de configuração global ou checkout ECC vizinho.

- [ ] Conferir os arquivos na referência fixada, suas dependências transitivas,
      licença, comandos incorporados e compatibilidade com OpenCode V2.
- [ ] Incorporar somente os recursos aprovados, mantendo procedência e
      registrando adaptações indispensáveis.
- [ ] Configurar descoberta local e permissões mínimas, sem instalar plugin ou
      modificar configuração global; inspecionar efeitos fora do projeto.
- [ ] Revisar o diff para excluir segredos, bancos e dados operacionais.
- [ ] Abrir PR próprio após o merge humano de E01.

**Aceite:** recursos selecionados e seus auxiliares estão disponíveis a partir
de arquivos versionados no projeto; configuração e procedência são auditáveis;
não há dependência de checkout móvel ou configuração global para disponibilizar
os recursos; diferenças V2 e limitações são registradas; PR revisado e
mergeado por humano. A execução funcional completa é verificada no E03.

### E03 — Validação funcional

**Entrega:** evidências reproduzíveis das jornadas e dos limites da integração.

**Estado:** aceite parcial das evidências funcionais; PR #3 mergeado. As
tentativas de correção do E03 estão encerradas; os itens não
comprovados permanecem não verificados, sem representar aceite funcional
completo. A experiência de flexibilização de permissões foi revertida.
Os resultados e limites estão em [evidências do E03](docs/m01-e03-validacao.md).

- [ ] Registrar versões efetivas do OpenCode, do serviço e do subconjunto ECC.
- [ ] Verificar descoberta e origem local de agentes, skills e comandos
      selecionados, sem confundir recursos globais com os do projeto.
- [ ] Comparar os recursos incorporados e suas adaptações com a origem fixada,
      usando os hashes registrados, em uma cópia limpa autorizada.
- [ ] Executar planejamento com `planner` e `architect` e obter uma proposta
      verificável; confirmar o comando `/plan`.
- [ ] Em área descartável autorizada, executar uma pequena tarefa de
      implementação com o agente primário, usando `/tdd` e a skill
      `tdd-workflow`: observar teste falhando pelo motivo esperado e depois
      passando. Não introduzir funcionalidade de produto fictícia.
- [ ] Executar revisão independente com `code-reviewer` e `/code-review`;
      verificar execução dos testes e usar `verification-loop` quando aplicável.
- [ ] Testar uma configuração ou recurso inválido e tornar a falha visível.
- [ ] Verificar isolamento e reversão em ambiente autorizado, observando
      alterações relevantes fora do projeto sem expor dados sensíveis.
- [ ] Registrar comandos, resultados, limitações e testes não executados;
      abrir PR próprio após o merge humano de E02.

**Critério original de aceite completo:** planejamento, implementação, revisão e testes são exercitados e
apresentam evidências; comandos, agentes e skills são comprovadamente os
recursos locais esperados; o caso inválido falha de forma identificável;
isolamento e reversão são demonstrados ou marcados como não verificados,
mantendo pendente o aceite correspondente; PR revisado e mergeado por humano.
Para o encerramento parcial solicitado, as pendências de autonomia, permissões,
isolamento e reversão passam ao M02. A configuração inválida, a correção de
achado real e as métricas completas também permanecem não demonstradas.

### E04 — Documentação

**Entrega:** orientações objetivas de uso e manutenção, baseadas no E03.

**Estado:** documentação do encerramento do M01 publicada no PR #4. O encerramento não elimina
as pendências do E03 transferidas ao M02.

- [x] Documentar pré-requisitos, componentes, origem e uso mínimo.
- [x] Descrever verificação, atualização, reversão e limites observados,
       referenciando evidências existentes em vez de duplicá-las.
- [x] Abrir PR próprio após o merge humano de E03.

**Aceite:** instruções reproduzem a integração efetivamente validada e
distinguem pendências de resultados comprovados; documentação não duplica
guias gerais do ECC; PR revisado e mergeado por humano.

### Dependências e riscos

- E01 → E02 → E03 → E04; cada épico depende do merge humano do PR anterior.
- O OpenCode V2 aceita recursos legados em diversos casos, mas a compatibilidade
  do subconjunto escolhido ainda não foi comprovada. E02/E03 devem identificar
  falhas em vez de presumir equivalência.
- Atualizações do ECC podem alterar prompts, dependências e comportamento.
  Fixação, revisão do diff e repetição do E03 reduzem o risco, mas não garantem
  saídas idênticas de modelos.
- Provedores, modelos, permissões, custos e disponibilidade do serviço
  influenciam a validação. Credenciais e dados operacionais ficam fora do Git.
- Se isolamento, licença, dependências ou compatibilidade não puderem ser
  demonstrados, interromper o épico afetado e solicitar decisão humana.

## M02 — Entrega autônoma

**Objetivo:** entregar um PR funcional, com CI aprovado e zero intervenções
humanas intermediárias. A revisão e o merge permanecem exclusivamente humanos.
Priorizar ECC/OpenCode nativos, isolamento simples efetivamente seguro, KISS e
YAGNI; até duas rodadas de correção e meta de cinco minutos, sem sacrificar
segurança. Não repetir validações do M01.

**Encerramento com ressalvas:** o PR #7 foi mergeado e seu CI passou. A
publicação E07 era específica daquela execução, com preparação e publicação no
host; não comprova um fluxo reutilizável de ponta a ponta nem autonomia geral.
Proteção de `main`, isolamento contra código hostil, reversão e métricas completas
permanecem não comprovados. O merge humano é regra operacional, não uma
proteção garantida pelo GitHub. Os limites anteriores do E03 continuam válidos
quando não explicitamente demonstrados.

### E05 — Ambiente operacional

**Estado: validado funcionalmente**, com limites documentados; PR #5 mergeado
no commit `a01cda8` conforme histórico local. Veja [E05](docs/m02-e05-ambiente.md).

- [x] T01: Configurar um ambiente Docker simples para OpenCode e ECC.
- [x] T02: Permitir e comprovar desenvolvimento, testes e Git local sem
      aprovações intermediárias no ambiente isolado.
- [x] T03: Comprovar acesso ao provedor de IA sem expor credenciais
      desnecessárias ou recursos do host.

### E06 — Desenvolvimento autônomo

**Estado: implementado, testado e revisado no Docker**; PR #6 mergeado.
Evidências e limitações: [E06](docs/m02-e06-desenvolvimento.md).

- [x] T01: Selecionar uma demanda real e útil.
- [x] T02: Executar a demanda com os agentes e skills existentes.
- [x] T03: Entregar código implementado, testado e revisado sem intervenção
      humana intermediária.

### E07 — Publicação autônoma

**Estado: PR #7 mergeado; CI remoto aprovado.**
Veja [E07](docs/m02-e07-publicacao.md).

- [x] T01: Separar acesso ao GitHub e manter merge humano neste fluxo. A
       exclusividade humana não é imposta pelo GitHub neste plano.
- [x] T02: Configurar CI mínimo.
- [x] T03: Publicar a demanda de CI no PR #7 com CI aprovado; a preparação e
       publicação no host não demonstram fluxo reutilizável.

### Pendências transferidas do E03

- Autonomia de desenvolvimento e testes em ambiente controlado, incluindo
  correção de achado real e teste posterior.
- Permissões e sua precedência efetiva, incluindo configuração ou recurso
  inválido, sem presumir segurança da execução de código dos testes.
- Isolamento em ambiente autorizado e sem exposição de dados sensíveis.
- Reversão da integração sem afetar dados ou configurações alheias.
- Métricas completas e cobertura, quando disponíveis e aplicáveis.

Referências: [ECC no commit fixado](https://github.com/affaan-m/ECC/tree/4adeee6732a12d1540f49a4d50a38ce8c97f9a53);
[configuração OpenCode](https://opencode.ai/docs/config);
[agentes](https://opencode.ai/docs/agents);
[skills](https://opencode.ai/docs/skills);
[comandos](https://opencode.ai/docs/commands).

## M03 — Confiabilidade

### E08 — Fluxo reutilizável

Adaptar o fluxo existente para receber uma nova demanda e entregar um PR com
CI aprovado, sem editar manualmente o código do fluxo. Reutilizar Docker,
OpenCode, ECC e o publicador; separar credenciais e manter merge humano.
Validar com uma demanda útil, sem presumir autonomia geral.

**Estado:** implementado e validado em uma demanda, com ressalvas; PR #8
mergeado. O PR de validação #10 tem base na branch do E08;
duas tentativas anteriores exigiram correções manuais do fluxo. Detalhes:
[E08](docs/m03-e08-fluxo.md).

### E09 — Tratamento de falhas

Tratar falhas e limitar correções a duas rodadas. **PR #11 mergeado.** Evidências e
limites: [E09](docs/m03-e09-falhas.md).

### E10 — Comprovação da autonomia

Três demandas reais foram publicadas individualmente com checks aprovados e
merge humano:

1. [PR #12](https://github.com/barbosarafael/pandorinha/pull/12): correção
   documental do estado do E04 no README.
2. [PR #13](https://github.com/barbosarafael/pandorinha/pull/13): opção
   `--quiet` no verificador de referências.
3. [PR #14](https://github.com/barbosarafael/pandorinha/pull/14): opção
   `--summary` no mesmo verificador.

**Encerramento com ressalvas:** os PRs e checks aprovados comprovam a publicação,
não autonomia geral. Tempo, tokens e contagem de intervenções de cada execução
não estão disponíveis nas evidências versionadas; não se afirma o cumprimento
desses critérios de medição. Permanecem os limites de isolamento e verificação
independente descritos em E08 e E09.

## M04 — Assistente pessoal

- **E11 — Interface de Chat:** interface funcional com histórico, respostas
  reais em streaming e contexto preservado pelo OpenCode. PR #15 mergeado.
- **E12 — Assistente conversacional:** integração aos agentes e skills do ECC.
  PR #16 mergeado; evidências e limites:
  [E12](docs/m04-e12-assistente.md).
- **E13 — Demandas pelo Chat:** solicitação, execução e acompanhamento pelo
  fluxo autônomo existente. Encerrado funcionalmente: no PR #41, o usuário
  confirmou a implementação funcional, o PR foi publicado e o CI aprovado.
  Não houve intervenção técnica humana; houve uma rodada de correção e o tempo
  total foi de 344 segundos. Tokens são desconhecidos e o uso efetivo do ECC
  não foi comprovado. Não se presume merge. Evidências e limites:
  [E13](docs/m04-e13-chat.md).

O M04 está encerrado funcionalmente para essa jornada, não como prova de
autonomia geral. Permanecem os limites anteriores de isolamento e rastreabilidade.

## M05 — Rastreabilidade operacional

**Objetivo:** tornar compreensível o percurso de uma demanda, do planejamento
ao resultado final. OBS01 (captura e normalização de eventos), OBS02 (integração
ao Chat) e OBS03 (cartão de acompanhamento) são a fundação existente para esse
trabalho, não evidência de rastreabilidade completa por tarefa.

Priorizar KISS, YAGNI e recursos existentes; investigar antes de decidir a
arquitetura. Preservar execução sequencial, aprovação inicial única, revisão
independente, isolamento, credenciais separadas, limite global de duas rodadas
de correção e merge exclusivamente humano. Não presumir segurança contra código
hostil nem eliminar ressalvas anteriores. Não há redesenho visual completo neste
marco.

### E14 — Tarefas planejadas

Identificar as tarefas planejadas de uma demanda com identificadores estáveis,
objetivos, critérios de aceite e dependências quando existentes; distingui-las
das tarefas efetivamente iniciadas.

**Aceite:** uma execução real apresenta tarefas identificadas e vinculadas à
demanda, distinguindo planejamento de início.

### E15 — Execução e evidências

Registrar início, estado, encerramento, responsáveis quando comprováveis,
resultados e evidências de cada tarefa. Distinguir observações verificáveis de
declarações dos agentes e registrar como não comprovado o que não tiver evidência.

**Aceite:** identificar o estado e o resultado de cada tarefa durante uma
execução real.

### E16 — Falhas e correções

Associar falhas e motivos de reprovação às tarefas ou etapas responsáveis, bem
como tentativas de correção e evidências de revalidação. Preservar resultados
anteriores e respeitar o limite global de duas rodadas de correção.

**Aceite:** em uma execução com falha, compreender o problema, a correção e seu
resultado, sem perder os resultados anteriores.

### E17 — Acompanhamento integrado

Integrar as informações estruturadas ao acompanhamento existente, preservar
registros após o encerramento e permitir diagnóstico. Validar uma demanda real
do início ao fim.

**Aceite:** a demanda validada pode ser acompanhada e diagnosticada com os
registros preservados após o encerramento.

**Aceite do M05:** responder quais tarefas foram executadas, quais falharam, por
quê, o que foi corrigido e qual foi o resultado final.

## M06 — Eficiência operacional

Medir tempo e tokens quando disponíveis, identificando dados indisponíveis sem
estimá-los; identificar gargalos e chamadas redundantes e otimizar modelos,
agentes e contexto com base em evidências. Buscar a meta de três minutos para
demandas simples sem comprometer os gates obrigatórios.

## M07 — Autonomia confiável

Comprovar cinco demandas reais consecutivas entregues pelo Chat com CI aprovado,
uma aprovação inicial por demanda e nenhuma intervenção manual no Plan ou Build.
Tratar falhas e impedimentos sem ocultá-los; revisão e merge são exclusivamente
humanos.

## M08 — Gestão de projetos

Gerenciar pelo Chat roadmaps, marcos, demandas, decisões, contexto, dependências
e entregas, evoluindo até a condução de um projeto completo.

## M09 — Experiência cotidiana

Oferecer uma experiência clara e confiável, com melhor navegação e gerenciamento
de conversas, aprovação e acompanhamento, sem dependência do terminal do
OpenCode.
