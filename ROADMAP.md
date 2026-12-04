# Pandorinha — roadmap

O Pandorinha pretende ser um assistente pessoal com agentes autônomos, priorizando
recursos existentes do ECC e do OpenCode.

| Marco | Objetivo | Estado |
| --- | --- | --- |
| M01 — Fundação | Planejar, integrar e validar o uso seletivo de ECC no OpenCode. | Encerrado com ressalvas do E03; E04 mergeado no PR #4 |
| M02 — Entrega autônoma | Entregar um PR funcional, com CI aprovado e zero intervenções humanas intermediárias. | Encerrado com ressalvas; E07 mergeado no PR #7 |
| M03 — Confiabilidade | Tornar o fluxo reutilizável, tratar falhas e comprovar autonomia em demandas reais. | Encerrado com ressalvas; E08–E10 publicados |
| M04 — Assistente pessoal | Disponibilizar um assistente pessoal por chat. | Encerrado funcionalmente com ressalvas; E13 validado no PR #41 |
| M05 — Próximo MVP | Demanda aprovada uma vez, PM, tasks sequenciais, revisão e entrega de PR pelo chat. | Planejado; não iniciado |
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

## M05 — Próximo MVP: da demanda ao PR

**Estado:** planejado. Os PRs #62 e #63 já corrigiram o CI e adicionaram
verificação de infraestrutura antes da implementação. O fluxo PM → tasks →
execução sequencial ainda não foi implementado.

**Objetivo:** permitir que a pessoa descreva uma demanda no Chat, aprove o
resultado esperado uma vez e acompanhe a execução até um PR com CI aprovado.
A revisão final e o merge continuam humanos.

### Fluxo e regras

1. O Chat esclarece a demanda e confirma o resultado esperado.
2. A pessoa aprova a demanda uma vez; não precisa aprovar as tasks técnicas.
3. O PM participa de toda demanda, simples ou média, e investiga somente o
   código e os testes relevantes.
4. O PM produz uma ou mais tasks delimitadas. Uma demanda simples pode ter
   uma única task.
5. O sistema valida o plano e executa o preflight existente antes de iniciar
   o desenvolvedor.
6. As tasks são executadas em sequência. Cada uma passa por implementação e
   revisão antes de ser considerada concluída.
7. Cada task permite no máximo uma correção. **Não existe limite global de
   correções por demanda.** Se a task continuar reprovada após sua correção,
   a demanda para.
8. Falha de preflight interrompe o fluxo antes de chamar o desenvolvedor.
   Erro sem evidência de defeito no código não aciona uma correção de código:
   a execução para e a causa aparece como desconhecida quando não puder ser
   comprovada.
9. O Chat mostra o estado registrado das tasks e os problemas observados,
   sem inventar etapa, causa ou resultado.
10. Ao terminar, o sistema executa as validações obrigatórias, publica um PR
    e acompanha o CI. A pessoa revisa e faz o merge.

### Limites do MVP

- Reutilizar o preflight do PR #63 e o CI corrigido no PR #62; não reimplementar.
- Reutilizar o cartão, os eventos e a persistência existentes quando adequados.
- Usar a configuração de modelos já existente; não criar seleção automática
  de modelo por papel ou complexidade.
- Não medir ou estimar tokens como parte deste MVP.
- Não adicionar Grill-me, novos frameworks, agentes, integrações, uma interface
  nova ou uma classificação ampla de erros de infraestrutura.
- Não implementar recuperação automática de processos após reinício.
- Não incluir a proposta do PR #64 como dependência: ela não foi integrada
  à main.

### Como o Build deve executar o roadmap

Trabalhar em **um épico por vez**, na ordem abaixo. Cada épico forma uma demanda
e um PR; o próximo começa após o merge humano do anterior. Dentro do épico,
executar as tasks em sequência e parar ao concluir ou ao encontrar um bloqueio.

Para cada task, o Build deve:

- inspecionar o código e os testes diretamente relevantes, sem fazer um
  levantamento geral do repositório;
- implementar somente o comportamento descrito;
- adicionar ou ajustar os testes necessários e atualizar a documentação
  afetada;
- executar os gates aplicáveis e solicitar revisão independente;
- corrigir no máximo uma vez por task e mostrar evidências do resultado;
- não começar tasks de outro épico, ampliar o escopo ou fazer merge.

### Épico 1 — Execução controlada

**Objetivo:** impedir espera indefinida e evitar chamadas de correção sem
evidência de que exista um defeito no código.

#### E1-T1 — Limitar a duração da execução principal

Aplicar um limite finito à chamada principal de execução, reutilizando os
controles existentes quando possível. Se não houver um limite adequado,
escolher um único valor padrão e documentá-lo; não criar uma interface para
configurá-lo.

**Aceite:** execução normal continua funcionando; timeout encerra ou tenta
encerrar o processo; o Chat distingue encerramento confirmado de resultado
não confirmado. Testes cobrem sucesso e timeout.

#### E1-T2 — Interromper falhas sem evidência de defeito no código

Reutilizar o preflight do PR #63. Uma falha de preflight não inicia o
desenvolvedor. Durante a execução, somente uma falha concreta de implementação,
teste ou revisão pode iniciar a correção da task. Falha operacional sem essa
evidência interrompe a demanda sem chamar o modelo para “consertar” código.

**Aceite:** testes comprovam que falha de preflight e erro sem evidência de
defeito não iniciam chamadas corretivas. A causa só é informada quando houver
evidência; caso contrário, aparece como desconhecida.

### Épico 2 — PM e plano de tasks

**Objetivo:** transformar toda demanda aprovada em trabalho delimitado, sem
pedir à pessoa para organizar tasks técnicas.

#### E2-T1 — Acionar o PM em toda demanda aprovada

Acionar o PM em demandas simples e médias. O PM investiga arquivos e testes
pertinentes e produz tasks com objetivo, escopo, critérios de aceite e
dependências, quando existirem. Não precisa ler todo o projeto nem entregar
relatório extenso.

**Aceite:** demanda simples gera uma task quando suficiente; demanda média é
dividida em tasks com critérios verificáveis. Informação essencial ausente
não é inventada.

#### E2-T2 — Validar o plano antes de iniciar o desenvolvedor

Validar estes campos obrigatórios em cada task: `id`, `título`, `objetivo`,
`escopo` e `critérios de aceite`. `dependências` é opcional e só deve ser
exigido quando houver dependência entre tasks. Impedir a implementação quando
o plano estiver ausente ou malformado. A validação verifica formato e campos;
não comprova que o PM compreendeu perfeitamente a demanda.

**Aceite:** plano ausente, malformado ou sem qualquer campo obrigatório
interrompe o fluxo antes de iniciar o desenvolvedor e apresenta o motivo.
Plano válido segue sem nova aprovação humana.

### Épico 3 — Execução, revisão e acompanhamento por task

**Objetivo:** executar tasks em sequência, revisar cada uma e mostrar seu
progresso no Chat.

#### E3-T1 — Executar uma task por vez

Entregar ao desenvolvedor a demanda aprovada, a task atual e o contexto
necessário. Não iniciar a próxima task enquanto a atual não estiver concluída.

**Aceite:** testes comprovam a ordem sequencial; falha ou bloqueio de uma task
impede o início das seguintes.

#### E3-T2 — Revisar cada task antes de concluí-la

Acionar o revisor após a implementação e registrar seu parecer para a task.
Uma revisão ausente, incompleta ou reprovada não é aprovação.

**Aceite:** task só fica concluída após o parecer requerido e as validações
definidas para ela; o resultado do revisor não é inferido pelo sistema.

#### E3-T3 — Aplicar uma correção por task

Permitir uma única correção para problema concreto de implementação, teste
ou revisão. Depois da correção, executar novamente a revisão e as validações
pertinentes. Não usar nem criar teto global por demanda.

**Aceite:** testes comprovam no máximo uma correção por task; segunda reprovação
interrompe a demanda sem outra chamada corretiva.

#### E3-T4 — Mostrar progresso das tasks no cartão do Chat

Integrar ao cartão existente a lista ordenada de tasks, sua task atual, o
estado observado, eventual correção e falha. Reutilizar eventos e persistência
existentes; não criar um segundo registro de estado. Usar somente estes estados: `pendente`, `em andamento`, `em revisão`,
`em correção`, `concluída` e `falhou`.

**Aceite:** estados correspondem a eventos registrados; causa ou encerramento
sem evidência aparecem como desconhecidos ou não confirmados; falhas não ficam
ocultas.

### Épico 4 — Validação do MVP

**Objetivo:** provar que o fluxo funciona de ponta a ponta e respeita seus
limites antes de declarar o MVP aceito.

#### E4-T1 — Cobrir os fluxos simples, médios e de falha

Adicionar testes de integração para uma demanda com uma task, outra com mais
de uma task, uma correção seguida de aprovação, uma task que continua falhando
após a correção, falha de preflight e erro sem evidência de defeito no código. Os testes usam agentes simulados e não fazem chamadas reais ao provedor de IA.

**Aceite:** testes verificam ordem, estados, chamadas feitas ou evitadas e
limite de uma correção por task. Falhas operacionais não consomem correção.

#### E4-T2 — Entregar e validar o fluxo completo

Executar os gates obrigatórios, abrir o PR do épico e confirmar o CI remoto.
Após o CI aprovado, a pessoa faz o aceite funcional no Chat, validando uma
demanda real simples e uma média. O Build não inventa essas demandas nem
simula o aceite com chamadas reais ao modelo.

**Aceite:** gates e CI aprovados; a pessoa validou os dois fluxos no Chat;
revisão e merge do PR continuam humanos.

### Critério de conclusão do M05

O MVP está concluído quando os quatro épicos foram mergeados, os testes e o CI
passam, e uma demanda simples e uma média foram validadas pelo Chat. A pessoa
continua responsável pela revisão e pelo merge de cada PR.

### Histórico

O planejamento anterior de M05, com seis épicos e as tarefas E14–E17, foi
substituído por este plano. Ele não define trabalho ativo nem regras atuais
de correção. OBS01–OBS03 e o cartão atual continuam sendo recursos existentes
a avaliar e reutilizar, não prova de que o acompanhamento por task já esteja
implementado.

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
