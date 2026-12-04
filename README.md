# Pandorinha

Fundação de um assistente pessoal que utiliza, de forma seletiva, recursos do
ECC no OpenCode. O M01 foi encerrado com as ressalvas do E03; a documentação
do E04 foi publicada e seu PR #4 foi mergeado. O aceite do E03 permanece
parcial, e suas pendências transferidas ao M02 não foram eliminadas.

## Pré-requisitos e configuração

- OpenCode V2 instalado e um provedor/modelo configurado. Na validação
  anterior, o executável e o serviço reportaram a versão `2.4.3`.
- Clone este repositório e abra o OpenCode na raiz do projeto, por exemplo
  com `opencode .`. A configuração local está em `opencode.json`; os recursos
  versionados ficam em `.opencode/`. Não é necessário instalar o plugin ECC
  nem manter um checkout ECC vizinho para disponibilizar esse subconjunto.
- A configuração local pede aprovação para comandos de shell e acesso a
  diretórios externos. `tdd-guide` também pede aprovação para edição;
  `planner`, `architect` e `code-reviewer` têm edição negada. Configurações
  globais, políticas e regras de agentes podem afetar as permissões efetivas.
- Um ambiente Docker experimental e isolado está em
  [M02 E05](docs/m02-e05-ambiente.md); uma tarefa mínima com o provedor foi
  concluída. As permissões mais amplas valem apenas na imagem.

## Recursos disponíveis

O agente primário `build` conduz a implementação e pode usar:

| Agente | Função |
| --- | --- |
| `planner` | Planejamento e riscos |
| `architect` | Arquitetura e decisões técnicas |
| `tdd-guide` | Orientação em desenvolvimento orientado a testes |
| `code-reviewer` | Revisão de qualidade e segurança |

As skills locais são `tdd-workflow`, para o ciclo TDD, e
`verification-loop`, para verificação de mudanças. Os comandos locais são:

- `/plan <tarefa>` — planejar uma mudança.
- `/tdd <tarefa>` — conduzir uma tarefa com TDD.
- `/code-review <escopo>` — solicitar revisão de código.

A origem, as adaptações e os hashes do subconjunto ECC estão em
[`.opencode/ECC-PROVENANCE.md`](.opencode/ECC-PROVENANCE.md), acompanhado da
[licença](.opencode/ECC-LICENSE). A referência é ECC `2.2.3`, commit
`4adeee6732a12d1540f49a4d50a38ce8c97f9a53`.

## Uso e manutenção

### Assistente pessoal local

Com Node.js 22, OpenCode `2.4.3` e provedor configurado, na raiz do projeto:

```sh
cd chat && npm ci && npm run dev
```

Acesse http://127.0.0.1:3000. O Next.js descobre o serviço local do OpenCode
e mantém sua autenticação no servidor. A sessão é preservada em cookie HTTP-only
e o histórico permanece no OpenCode. A aplicação é somente para uso local e não
possui autenticação própria: não exponha a porta à rede ou a um proxy público.
O Pandorinha conversa, esclarece dúvidas e ajuda a planejar; pode consultar os
agentes `planner`, `architect`, `tdd-guide` e `code-reviewer` e carregar as
skills locais do ECC. O Chat mostra os subagentes acionados. A sessão aplica
restrições também herdadas pelos subagentes: edição, shell e outras ferramentas
não autorizadas são negadas. As skills podem sugerir operações, mas o assistente
não recebe acesso ao shell. As permissões de ferramentas não são uma sandbox para plugins nem
protegem contra código hostil executado fora desse mecanismo.

Para executar, converse e defina uma demanda, selecione a mensagem que marca
seu início e escolha **Preparar execução**. O assistente consolida a conversa
desde esse ponto e o eventual texto ainda não enviado; se encontrar ambiguidades,
apresenta perguntas para esclarecimento. Confira e ajuste o rascunho editável
e o título contextual do PR antes de clicar em **Aprovar e executar**. O título
deve ter até 80 caracteres e uma única linha. Selecione novamente o início para
cada demanda. Escolha explicitamente implementação para continuar: validação
operacional sem implementação não é suportada por esse fluxo. A escolha depende
do usuário, não é uma classificação semântica automática do texto.
A única aprovação inicia o E08 no backend; a demanda será publicada no PR, sem
incluir segredos ou dados privados. O Chat apresenta etapas reais, resultado,
link quando disponível e CI. A reserva do Chat permite uma demanda por vez
em memória, mas não sobrevive ao reinício do servidor. O E08 usa `flock` não
bloqueante entre execuções que usem o mesmo arquivo de lock e compartilhem a
semântica de `flock`. São permitidas até duas correções; o merge continua humano.
São necessários Docker, imagem e
credenciais E08, GitHub CLI autenticado e uma cópia Git limpa com `main` local
sincronizada com a remota. O último cartão é persistido por conversa, com as
limitações de recuperação descritas abaixo. Veja [E13](docs/m04-e13-chat.md)
e [M03 E08](docs/m03-e08-fluxo.md).

### Aprovação, execução e validação (R01)

Antes da execução, revise o escopo, o título e o conteúdo da demanda: **Aprovar
e executar** é a única aprovação no Chat. A execução E08 ocorre em uma cópia
isolada no Docker, sem alterar diretamente a árvore de trabalho; o host
identifica a sessão OpenCode e a retoma explicitamente nas correções. Se não
conseguir identificar ou recuperar a sessão, interrompe o fluxo em vez de
iniciar outra sessão deliberadamente. A prova R01 demonstrou essa continuidade
entre contêineres e o isolamento do histórico de uma sessão independente no
cenário testado, não uma fronteira de segurança para quem acessa o mesmo volume.

Após o relato de sucesso do agente, o host executa **sequencialmente** os gates
locais em Docker restrito: `python3 -m unittest discover -s tests`, `npm ci`,
`npm test` e `npm run build` (os três últimos em `chat/`; o build verifica
TypeScript). Cada comando precisa terminar com código zero. Falhas de
implementação, revisão, testes ou CI podem consumir até duas correções no total;
uma falha local impede a publicação até ser resolvida. O host então publica
branch e PR e consulta os checks remotos. PR aberto não equivale a CI aprovado:
checks ausentes, pendentes ou com falha exigem verificação antes de qualquer
merge. O fluxo não faz merge; revisão e merge continuam humanos. Consulte
[o contrato e os limites do E08](docs/m03-e08-fluxo.md), incluindo a
[prova R01](docs/m03-e08-fluxo.md#r01--prova-de-continuidade).

O cartão permite exportar em Markdown o resumo estruturado da execução encerrada,
inclusive após reinício, sem demanda, motivos ou logs. Uma execução recuperada
sem resultado é identificada como não confirmada e pode ainda estar ativa.
Quando conhecido, o cartão encerrado mostra o horário local de encerramento
observado pelo servidor; cartões antigos sem essa informação não recebem uma
data estimada. Uma falha de gravação pode impedir sua recuperação.

Para verificar referências literais a arquivos nos valores de um JSON:

```sh
python3 scripts/check_file_references.py
python3 scripts/check_file_references.py caminho/opencode.json
python3 scripts/check_file_references.py --quiet caminho/opencode.json
python3 scripts/check_file_references.py --summary caminho/opencode.json
```

O padrão é `opencode.json` no diretório atual. Caminhos relativos nas
referências são resolvidos a partir do diretório do JSON; caminhos absolutos
são aceitos. A verificação percorre valores de objetos e listas, procurando
`{file:caminho}` em strings, inclusive várias por string. O alvo deve ser
arquivo regular. Retorna 0 em sucesso, 1 com `FILE_NOT_FOUND` em stderr para
cada caminho ausente ou que não seja arquivo e 2 com `CONFIG_ERROR` para erro
de leitura ou JSON inválido.
Use `--quiet` para suprimir apenas a mensagem de sucesso em stdout; códigos de
saída e diagnósticos de erro em stderr permanecem inalterados.
Use `--summary` para mostrar, apenas em caso de sucesso, o total de ocorrências
reconhecidas (inclusive repetições) e o número de caminhos literais distintos,
inclusive quando ambos são zero. `--summary` e `--quiet` são incompatíveis.

É uma inspeção local, sem rede, sem ler conteúdo dos arquivos referenciados ou
credenciais. Não examina chaves JSON, marcadores vazios ou incompletos, não
expande variáveis ou `~`, nem valida esquema, configuração combinada ou
semântica completa do OpenCode. Strings sem referências reconhecidas passam;
um resultado positivo não garante que a configuração seja válida.

Inicie uma sessão na raiz e descreva a tarefa ou invoque um dos comandos
acima. Examine os pedidos de permissão antes de aprová-los. As evidências
anteriores, inclusive os comandos executados e suas limitações, estão em
[M01 E03 — evidências parciais](docs/m01-e03-validacao.md); não são garantia
de que a configuração efetiva seja idêntica em outro ambiente.

Para atualizar o subconjunto ECC, escolha deliberadamente uma referência
fixa, revise origem, licença, dependências e adaptações e registre a nova
procedência no mesmo PR. A reversão deve restaurar uma revisão versionada
anterior do subconjunto e de sua referência, sem descartar alterações de
terceiros; ela ainda não foi demonstrada. Consulte o [roadmap](ROADMAP.md)
antes de realizar essas operações.

## Limitações conhecidas

O aceite do E03 é **parcial**: autonomia, permissões efetivas e sua
precedência, isolamento e reversão não foram comprovados e foram encaminhados
ao M02. Também não foram demonstrados o tratamento de configuração inválida,
a correção de um achado real de revisão e cobertura completa. Testes executam
código com os privilégios do usuário; permissões do OpenCode não constituem
uma sandbox. Não armazene credenciais ou dados operacionais no repositório.
# Persistência do acompanhamento do chat

O último cartão de execução de cada conversa é salvo separadamente em
`$PANDORINHA_EXECUTION_DIR`, ou, por padrão, em
`${XDG_DATA_HOME:-~/.local/share}/pandorinha/execution`. O identificador da
conversa é convertido em SHA-256 para formar o nome do arquivo. O snapshot
contém apenas UUID, eventos e resultado validados e tempo decorrido, sem demanda,
título ou saída livre. Diretórios e arquivos novos usam permissões 0700 e 0600;
o diretório deve ser privado e persistente. As gravações são serializadas por
conversa no processo e substituem o arquivo por rename atômico.

A primeira gravação é obrigatória antes de iniciar o E08. Falhas posteriores
são indicadas no cartão em memória e podem impedir sua recuperação após reinício.
Após reinício, uma execução anteriormente ativa é exibida com estado e resultado
não confirmados e tempo congelado no último snapshot; o processo pode ainda estar
ativo e não é reconciliado com o cartão. Antes de iniciar outra demanda após
reinício, verifique o processo E08 anterior, o PR e o CI no GitHub. O bloqueio
do E08 não garante controle de contêineres órfãos após interrupção abrupta.
Arquivo ausente significa
que não há cartão; corrupção ou armazenamento inacessível são reportados como
erro. O mecanismo pressupõe uma única instância do servidor de chat; não fornece
exclusão mútua entre processos ou hosts, nem garantia de durabilidade contra
queda de energia. Os metadados e eventos de sessão do OpenCode não são o
resultado validado do E08, por isso não são usados como registro do cartão.
