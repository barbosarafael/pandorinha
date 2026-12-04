# M03 E08 — Fluxo reutilizável

## Uso

Requer a imagem e o volume autenticado de [E05](m02-e05-ambiente.md), Docker,
Git e `gh` autenticado no host. A conta GitHub precisa poder publicar branches e
abrir PRs. A árvore deve estar limpa. Antes de criar a cópia isolada, o fluxo
busca a branch `--base` no mesmo repositório remoto usado pelo E08, sem exigir
um remoto `origin` local. Se estiver atrasada, atualiza a base exclusivamente
por fast-forward e somente quando ela estiver selecionada; se estiver à frente
ou divergente, ou atrasada com outra branch selecionada, interrompe. Colisões
com arquivos locais, inclusive ignorados, impedem a atualização. O fluxo confirma
novamente a igualdade com a base remota antes de prosseguir.
Escreva a demanda em arquivo UTF-8 fora do repositório, sem segredos:

```sh
python3 scripts/run_e08.py --base main --branch feat/exemplo \
  --title "Uma demanda útil" --demand /caminho/demanda.txt \
  --result /caminho/resultado.json
```

O fluxo clona a base local, cria branch em uma cópia Git não montada, entrega
uma cópia sem `.git` ao OpenCode no Docker e copia os arquivos resultantes de
volta; links simbólicos, arquivos especiais e `.git` são recusados. Cria commit,
usa o publicador do host, abre PR e aguarda os checks via `gh` por até cinco
minutos. Não executa
código da demanda no host e não faz merge. A demanda integra o corpo público
do PR. A branch remota não pode existir. `--base` permite testar uma mudança do
próprio fluxo numa branch de PR, sem pressupor que já tenha sido mergeada.

## Limites

O processo de engenharia em [AGENTS.md](../AGENTS.md) distingue demandas por
risco e incerteza. Em demandas complexas orienta planejamento, arquitetura,
revisão antecipada, implementação/TDD e revisão final sequenciais. A revisão
antecipada avalia o plano mesmo sem diff; sem Git, a revisão final explicita
limites e usa os arquivos e evidências disponíveis. Estas são orientações:
o host não garante a delegação, a sequência ou o conteúdo dos pareceres.

Em execução autônoma, bloqueio ou falta de evidência na revisão antecipada
deve ser relatado como falha ao host, sem loops internos adicionais. O host
decide a retomada no mesmo orçamento global de até duas correções. Ressalvas
não bloqueantes não obrigam corrigir recomendações opcionais. A entrega desta
modalidade requer PR publicado com CI aprovado; o merge humano é separado,
após revisão. Isso não altera o sucesso local nem o contrato JSON do contêiner.

A aprovação única da demanda no Chat abrange o plano técnico derivado que
preserve objetivo, critérios de aceite, restrições e escopo aprovados. O plano
registra decisões técnicas e riscos, sem dispensar revisões obrigatórias.
Mudança de escopo, contradição ou decisão material não autorizada interrompe a
execução: o contêiner relata a pendência ao host como falha, sem pedir aprovação
interativa nem presumir autorização. Fora do E08, `/plan` pede confirmação
quando não há aprovação aplicável. As instruções não garantem obediência.

O E09 adiciona até duas rodadas de correção para implementação, revisão, testes
ou CI, compartilhadas por toda a execução. O prompt exige revisão independente
do `code-reviewer` ECC para mudanças de código. O OpenCode informa o resultado
em JSON; esse relato não é uma comprovação independente de que a revisão ocorreu:
o host não verifica a chamada ou a conclusão do revisor. Uma falha
relatada pelo agente, inclusive na revisão ECC, continua impedindo a publicação.
As instruções pedem os pareceres `APROVADO`, `APROVADO_COM_RESSALVAS`,
`BLOQUEADO` ou `INCONCLUSIVO`: ressalvas não bloqueantes não são falhas
automáticas; requisitos obrigatórios e de segurança continuam bloqueantes, e
parecer inconclusivo não autoriza publicação. Essas instruções orientam os
agentes, mas o host não garante deterministicamente que o parecer seja emitido
ou respeitado. O formato JSON e os gates do host não são alterados por isso.
O E08 identifica a sessão principal pelos eventos JSON do OpenCode e usa seu ID
explicitamente nas correções, inclusive após falha de CI. Antes de retomar,
consulta a API nativa no mesmo volume e workspace; sem identificação ou sessão
disponível, encerra sem criar outra sessão deliberadamente. O volume persistente
contém o histórico das sessões e requer proteção; os eventos brutos não são
publicados nem encaminhados ao chat. A consulta e a retomada são operações
separadas, não uma transação contra exclusão concorrente da sessão.
Para limitar memória, eventos acima de 1 MiB posteriores à identificação são
descartados sem verificar seu conteúdo ou ID; eventos menores são verificados.
O agente executa testes de desenvolvimento pertinentes e validações explícitas
sob sua responsabilidade, sem repetir automaticamente toda a suíte por ser
executada pelo host. Sucesso local não comprova os gates posteriores. Após um
relato de sucesso, o host executa sequencialmente no Docker restrito
`python3 -m unittest discover -s tests`, `npm ci`, `npm test` e `npm run build`
(os três últimos em `chat/`). O build inclui a verificação TypeScript. Cada
comando precisa terminar com código zero; a primeira falha interrompe a sequência
e entra no orçamento de correções. As validações não montam o volume de
credenciais OpenCode, HOME do host ou socket Docker. `npm ci` requer rede.
Os demais comandos rodam com rede desativada. As validações usam cópia
descartável do workspace; alterações em arquivos publicáveis são recusadas.
A cópia é montada somente para leitura; `node_modules` e `.next` usam áreas
graváveis separadas e descartáveis. O arquivo gerado `next-env.d.ts` também
usa um arquivo descartável; se já existir, seu conteúdo inicial é preservado.
Os demais arquivos do projeto, inclusive `tsconfig.json`, permanecem somente
para leitura: uma alteração automática exigida pelo Next neles causa falha,
mesmo que fosse possível em um checkout gravável do CI.
A saída não confiável nunca é enviada como evento do chat. Para cada validação
malsucedida, até 64 KiB (início e fim) são preservados em
`validacao-<número>.log` no diretório privado da execução (arquivo 0600,
diretório 0700), sob a mesma política de retenção dos relatórios. Pode conter
dados sensíveis e não deve ser compartilhada. Apenas classificações fixas e
códigos de erro TypeScript são encaminhados à rodada seguinte como dados não
confiáveis, nunca como instruções; a saída bruta não é enviada ao agente nem
ao navegador. Uma falha sem classificação requer reproduzir o comando.
Cada comando tem limite de 600 segundos; em timeout o host tenta remover o
contêiner e registra eventuais erros de limpeza.
Se a remoção falhar, a execução é interrompida e requer inspeção do host.
O contrato corresponde ao CI atual e precisa ser atualizado se ele mudar.
O host registra o resultado e os motivos em `--result`, fora do repositório.
O host também preserva os relatórios de cada tentativa existentes em
`~/.local/state/pandorinha/e08/<uuid>/tentativa-0.json` (inicial),
`tentativa-1.json` e `tentativa-2.json`, os resultados objetivos em
`validacoes-<número>.json` para cada tentativa que chegou à validação, e o resultado do host em
`resultado.json`. No chat o UUID é o sufixo da branch `chat/demanda-<uuid>`;
no uso direto é gerado pelo host. Para consultar localmente, liste os diretórios
por data com `ls -lt ~/.local/state/pandorinha/e08/` e leia os arquivos da
execução desejada. São dados potencialmente sensíveis: não compartilhe os
arquivos nem seus motivos. Diretórios e arquivos são privados (0700 e 0600);
o local não é montado no contêiner nem enviado ao navegador. Além da saída
limitada das validações malsucedidas, não são copiados logs brutos.
Relatórios não existentes não são inventados, e links, arquivos
especiais e relatórios maiores que 1 MiB não são arquivados. A retenção é de
até 50 execuções, removendo as mais antigas ao iniciar uma nova execução;
não depende do encerramento da demanda. Uma falha de armazenamento impede
confirmar sucesso. Interrupções abruptas ou erros de I/O ainda podem impedir
o registro; a retenção não recupera retroativamente arquivos já apagados.
O relatório do contêiner descreve apenas implementação, revisão e testes
locais: aceita as etapas `implementação`, `revisão`, `testes` e `execução`.
Uma pendência de CI remoto não impede o sucesso local; publicação e confirmação
dos checks são responsabilidade do host. Relatórios fora desse contrato são
inválidos, não convertidos em sucesso. Após falha de CI, o contêiner recebe o
diagnóstico para correção e testes locais, e o host publica e verifica novamente.
Falhas de preparação e publicação encerram o fluxo sem correção automática.
Se push funcionar e criação de PR falhar, a branch remota
permanece para inspeção humana. Se checks não estiverem disponíveis ou falharem,
o PR pode continuar aberto sem CI aprovado. Revise o PR e seus checks antes de
qualquer merge humano. A consulta mostra os checks já registrados naquele
momento; não comprova que um check adicional não aparecerá depois. Não há
proteção de `main` comprovada no GitHub.

### Diagnóstico, correção e encerramento

A tentativa inicial não consome o orçamento. Uma falha relatada pelo agente,
uma execução ou relatório inválido, uma validação local obrigatória malsucedida
ou uma falha confirmada de check de CI pode iniciar uma correção. Timeout, checks
pendentes ou ausentes, resposta inválida e erro de consulta encerram com CI não
confirmado, sem iniciar correções nem consumir seu orçamento. O PR publicado
permanece disponível e seus checks devem ser conferidos antes do merge. O host passa o resultado
da falha anterior ao contêiner e solicita correção, nova revisão e testes locais;
o diagnóstico e as saídas são dados não confiáveis, não instruções. Para falhas
das validações do host, o diagnóstico contém somente as classificações e códigos
permitidos descritos acima. Para CI, o motivo da falha é repassado; a saída bruta
das validações locais permanece no log privado, indisponível ao contêiner.

As duas correções são compartilhadas entre todas essas etapas, inclusive falhas
de CI após a publicação. Uma correção bem-sucedida após falha de CI é publicada
na mesma branch e o host consulta os checks novamente. Se persistir uma falha
quando as duas correções já tiverem sido usadas, o fluxo encerra com falha, sem
uma terceira correção; o resultado do host registra o motivo, o histórico e o
número de rodadas. Antes da publicação, isso impede abrir o PR; após a publicação,
a branch ou o PR existente pode permanecer para inspeção humana.
Se uma exceção do host interromper uma correção antes de a rotina retornar, o
contador `rodadas_correcao` no resultado pode permanecer desatualizado: a rodada
já iniciada não é necessariamente refletida nele.

O volume de autenticação OpenCode fica acessível ao código dentro do contêiner;
rede, workspace e Docker não são sandbox contra código hostil. Não forneça
demandas ou código não confiáveis. A separação evita montar credenciais GitHub
ou HOME do host, mas não garante que o modelo não exponha dados do volume.
O fluxo não analisa semanticamente o diff ou segredos gerados: CI verde não
substitui revisão humana. O modelo e a imagem seguem os nomes usados no E05.
O workspace sem Git impede checkpoints TDD no contêiner; o commit de entrega é
feito no host após a execução.

O prompt orienta validações locais sequenciais: testes, TypeScript, build e
outras verificações aplicáveis devem ocorrer uma por vez, aguardando cada
execução, inclusive em correções e tarefas delegadas a subagentes ECC. Não se
deve instruir agentes diferentes a validarem simultaneamente. Essa orientação
não é imposição técnica para as ações do agente; as validações obrigatórias
do host, por sua vez, são executadas sequencialmente e registram comando,
diretório, código de saída e duração. Apenas comandos iniciados são registrados;
um código nulo indica falha ao iniciar o Docker. No chat, `experimental.cpus: 1` configura um worker
do build do Next.js; esse limite não necessariamente restringe todos os
processos ou threads.

O agente já executa no Docker restrito do Pandorinha. Uma validação nesse
ambiente atende ao requisito de execução no Docker quando corresponde ao
cenário solicitado, sem iniciar contêiner aninhado ou exigir o daemon ou socket.
Validações adicionais dependentes do host são identificadas separadamente.
Além da confirmação do CI remoto, a validação obrigatória posterior do host
fica pendente até o relato de sucesso local; essa pendência não significa
aprovação nem autoriza publicação. Outros requisitos obrigatórios realmente
pendentes, sem evidência equivalente ou malsucedidos impedem declarar sucesso.
A confirmação do CI remoto continua sendo responsabilidade do host, conforme o
contrato acima.

## Validação real

### ENG01 — descoberta de instruções

Segundo a evidência sintética já obtida, OpenCode 2.4.3 executou no Docker com
restrições E08, em workspace sem `.git` preparado via `git archive`. Um
marcador sintético exclusivo foi inserido em `AGENTS.md` temporário, fora do
repositório. Uma sessão nova o identificou sem ferramentas; no controle negativo
uma nova sessão sem marcador respondeu AUSENTE. A retomada da mesma sessão em
outro contêiner identificou o marcador e a regra E08. Em teste de delegação,
o `code-reviewer` prévio, sem ferramenta, retornou o marcador e INCONCLUSIVO
por plano insuficiente. OpenCode 2.4.3 standalone no host também identificou
o marcador.

Esta evidência limitada não garante obediência às instruções. Não houve teste
de compactação nem teste comportamental completo por categoria. Não são
incluídos logs brutos, identificadores de sessão, marcadores ou segredos.

### R01 — prova de continuidade

Em OpenCode 2.4.3 na imagem `pandorinha-e05:local`, com volume E05 autenticado,
workspace descartável e as restrições Docker do E08, uma execução com
`--format json` criou a sessão `ses_dc787cfcaffeT1bIjCGRsAwRsX` e delegou ao
`planner` ECC uma avaliação de isolamento. A resposta incluiu o código
`RIO-AZUL-7384` e o marcador `LAGOA-VERDE-5921`. Outra execução, em novo
contêiner e com `--session` apontando para esse ID, recuperou ambos, identificou
o `planner` e resumiu sua recomendação sem consultar arquivos ou ferramentas.
Uma sessão independente (`ses_dc7877fe2ffei9lz9BzyEaPKdK`) respondeu
“NÃO HÁ CONTEXTO ANTERIOR”. Esse teste demonstra isolamento de histórico no
cenário exercitado, não uma fronteira de segurança entre processos com acesso ao
mesmo volume. Não houve PR experimental. Uma execução adicional da função E08
retomou o mesmo ID em dois contêineres com código de saída zero.

Os testes `tests/test_e08_session.py` foram executados em RED (funções ainda
ausentes) e GREEN após a implementação. As jornadas incluem identificação,
retomada explícita e interrupção sem sessão; os testes de retenção, validação e
CI verificam também a reutilização do mesmo ID nas correções simuladas. Não foi
medida cobertura; a prova funcional não substitui os gates obrigatórios.

Foi usada uma única demanda: corrigir a afirmação desatualizada no README de que
o E04 aguardava revisão, preservando a ressalva do E03. A terceira execução,
sem intervenções durante sua execução, abriu o [PR #10](https://github.com/barbosarafael/pandorinha/pull/10)
para a branch do E08, não para `main`. Os dois checks `test` e o GitGuardian
passaram; o diff contém apenas a correção solicitada. A publicação do E08 e o
merge de ambos os PRs permanecem sujeitos à revisão humana.

As duas primeiras tentativas da mesma demanda não concluíram o fluxo. A primeira
enviou a branch `feat/e08-validacao-readme`, mas `gh pr create` falhou pela
ausência de remoto na cópia Git. Após correção manual do fluxo, a segunda abriu
o PR #9, mas a espera falhou porque o `gh` 2.4.0 instalado não suporta
`pr checks --watch`; o PR #9 foi fechado como duplicado, sem excluir branches.
Após outra correção manual, a terceira execução concluiu. Essas intervenções
impedem alegar que toda a validação, desde a primeira tentativa, foi autônoma.
Naquela validação o fluxo ainda não implementava correção automática. Tempo e tokens não
foram medidos; esta validação não é uma das três comprovações do E10.

## Testes do fluxo

### Estabilização: validações determinísticas

As jornadas foram derivadas da demanda de estabilização, sem plano externo:
não publicar quando o agente declara sucesso mas um comando falha; preservar
falhas da revisão ECC; registrar evidências privadas; executar o contrato do CI
sequencialmente sem credenciais. RED: `python3 -m unittest discover -s tests
-p test_e08_validation.py` falhou pela ausência de `run_validations` e
`apply_validations`. GREEN: o mesmo comando passou com quatro testes. Uma
segunda rodada RED identificou ausência de isolamento da cópia, descarte da
saída e tratamento de timeout; GREEN passou com sete testes. Um RED adicional
reproduziu falha não detectada na remoção; GREEN passou com oito testes.

Em execução controlada sem modelo, o Docker restrito executou o contrato
completo: testes Python, `npm ci`, testes Node e build retornaram código 0.
Um comando sintético retornou 17, foi registrado e impediu o próximo comando.
Outra execução tentou modificar e restaurar um arquivo entre etapas: a primeira
gravação foi recusada pelo Docker e a etapa seguinte não foi iniciada. Um timeout
sintético foi registrado e o contêiner não estava presente após a remoção.
Os testes simulados também verificam que falhas de revisão e de validação
impedem publicação e que a cópia de validação não altera o workspace original.
Cobertura percentual não foi medida: `python3 -m coverage --version` informou
que o módulo não está instalado. Essas verificações não demonstram segurança
contra código hostil nem substituem a revisão humana.

Verificações finais do PR #32: os testes reproduziram RED para links simbólicos
nos destinos e no diretório pai, para o arquivo gerado ausente e para o falso
bloqueio de um placeholder não ignorado; GREEN passou com 11 testes via
`python3 -m unittest discover -s tests -p test_e08_validation.py`. Antes da
correção, em cópia limpa sem `next-env.d.ts`, `node_modules` ou `.next`, o build
retornou 1 com erro `EROFS` em `next-env.d.ts`. Após a correção, o mesmo fluxo
completo em Docker retornou 0 em cada um dos quatro comandos. Links para
diretórios externos e destinos inexistentes foram testados sem criação externa.

As jornadas e testes foram derivados da solicitação E08. RED:
`python3 -m unittest discover -s tests -p test_e08_flow.py -v` falhou porque
`scripts/run_e08.py` não existia. GREEN: o mesmo comando passou inicialmente
com 3 testes. Para as duas correções, novos testes falharam respectivamente
pela ausência do remoto e pela ausência de espera compatível, passando após as
alterações. A versão final tem 5 testes para nomes, sincronização,
recusa de links e metadados Git, configuração do remoto e espera de checks.
A suíte completa passou com 14 testes. Os testes unitários não simulam Docker,
GitHub ou o provedor; a execução real é evidência separada. `python3 -m
coverage --version` falhou porque o módulo não está instalado; cobertura não
foi medida.
