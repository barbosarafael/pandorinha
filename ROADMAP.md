# Pandorinha — roadmap

O Pandorinha pretende ser um assistente pessoal com agentes autônomos, priorizando
recursos existentes do ECC e do OpenCode.

| Marco | Objetivo | Estado |
| --- | --- | --- |
| M01 — Fundação | Planejar, integrar e validar o uso seletivo de ECC no OpenCode. | Encerrado com ressalvas do E03; E04 mergeado no PR #4 |
| M02 — Entrega autônoma | Entregar um PR funcional, com CI aprovado e zero intervenções humanas intermediárias. | Encerrado com ressalvas; E07 mergeado no PR #7 |
| M03 — Confiabilidade | Tornar o fluxo reutilizável, tratar falhas e comprovar autonomia em demandas reais. | Encerrado com ressalvas; E08–E10 publicados |
| M04 — Assistente pessoal | Disponibilizar um assistente pessoal por chat. | Encerrado funcionalmente com ressalvas; E13 validado no PR #41 |
| M05 — Autonomia Operacional | Tornar as entregas pelo Chat confiáveis, rastreáveis e eficientes. | Não iniciado |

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

## M05 — Autonomia Operacional

**Objetivo:** comprovar entregas reais repetíveis pelo Chat, com evidência
auditável do ECC e medidas de eficiência, culminando em melhorias da própria
Pandorinha. Não implementar os épicos neste planejamento. Priorizar recursos
nativos do ECC e OpenCode, KISS e YAGNI; preservar isolamento, credenciais
separadas, até duas rodadas de correção, revisão independente e merge humano.
Não presumir segurança contra código hostil nem eliminar ressalvas anteriores.

### E14 — Confiabilidade operacional

**Objetivo:** verificar a confiabilidade em demandas reais de complexidades
distintas e a repetibilidade das entregas.

**Aceite:** executar pelo Chat ao menos três demandas reais distintas,
classificadas antes da execução como simples, média e complexa, justificando
a classificação; repetir a jornada em pelo menos duas demandas de cada classe,
totalizando no mínimo seis execuções de demandas distintas. Registrar para
cada execução aprovação, resultado, intervenções técnicas humanas, correções,
revisão independente, testes, PR e CI. Todas devem chegar a PR individual
com CI aprovado, sem intervenção técnica humana intermediária e dentro do
limite de correções; falhas e tentativas não podem ser omitidas. Merge humano.

### E15 — Rastreabilidade do ECC

**Objetivo:** comprovar o acionamento e a conclusão dos agentes e skills ECC
pertinentes, distinguindo observações de declarações do modelo.

**Aceite:** em ao menos uma demanda real, registrar para cada agente e skill
ECC exigido ou escolhido sua identidade, motivo de uso, acionamento, conclusão
e resultado, com evidência objetiva verificável do ambiente ou dos eventos
de execução, vinculada à execução. Declaração do modelo, descoberta ou mera
disponibilidade não comprovam acionamento ou conclusão; registrar esses casos
como não comprovados. A revisão independente pelo `code-reviewer` deve estar
entre os usos comprovados. Não expor credenciais ou dados operacionais.

### E16 — Eficiência operacional

**Objetivo:** medir tempo e tokens quando disponíveis, identificar gargalos e
desperdícios e buscar demandas simples em até três minutos.

**Aceite:** registrar por execução o tempo total entre aprovação e resultado,
tempos das etapas disponíveis, correções e tokens quando fornecidos por fonte
verificável; marcar medições indisponíveis como desconhecidas, sem estimá-las.
Analisar as execuções do E14, identificar gargalos e desperdícios com base nas
medições e documentar ações propostas ou a ausência de dados suficientes. Nas
demandas simples, comparar cada tempo com a meta de 180 segundos; informar
quantas a atingiram, sem apresentar a meta como garantia ou sacrificar gates.

### E17 — Consolidação da autonomia

**Objetivo:** comprovar melhorias da própria Pandorinha desenvolvidas pelo Chat,
sem recorrer manualmente ao Plan e ao Build.

**Aceite:** entregar pelo menos uma melhoria real da própria Pandorinha,
solicitada pelo Chat com uma única aprovação inicial e sem acionamento manual
do Plan ou Build nem intervenções técnicas humanas intermediárias. Registrar
evidências da jornada, revisão independente, testes, PR publicado e CI aprovado;
o merge é humano, nunca automático. A ausência de evidência suficiente não
comprova autonomia. Preservar os limites de segurança e correção acima.
