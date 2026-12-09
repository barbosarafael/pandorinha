# Pandorinha

Você pede, os agentes planejam, constroem e revisam. Você aprova o plano e faz o merge.

## Instalar (uma vez, no Linux)

Precisa de: Claude Code logado na conta Pro, `git`, `gh`, `python3` e Google Chrome (para as imagens antes e depois).

```bash
gh auth login
git clone https://github.com/barbosarafael/pandorinha.git
unzip pandorinha.zip -d pandorinha   # ajuste o caminho do zip
cd pandorinha
git add .
git commit -m "Primeira versão da Pandorinha"
git branch -M main
git push -u origin main
```

Este primeiro envio para a main é feito por você, no seu terminal.

Depois, no GitHub: **Settings > Branches** (ou **Rules**), exija pull request para a `main`.
Em repositório privado no plano gratuito, essa opção pode não valer.

## Usar

Terminal 1, a tela:
```bash
python3 painel/servidor.py
```
Abra o endereço mostrado no terminal (`http://localhost:8765/#...`)

Terminal 2, a fábrica:
```bash
claude
```
Aceite confiar na pasta e digite:
```
/build crie um guia.md explicando como pedir, aprovar e fazer o merge
```

1. Leia o plano e responda `ok`, `ajustar ...` ou `cancelar`.
2. No terminal, testar, salvar, enviar e abrir a PR não pedem permissão; editar arquivos pode pedir, e mudar as regras da fábrica pede. Pelo painel, a construção roda com permissão total (riscos no `guia.md`).
3. No painel, veja o parecer e o antes e depois. Abra a PR e faça o merge no GitHub.

Mais detalhes no `guia.md`.

Depois do merge: `git switch main && git pull` e reinicie o Claude Code.

## Consumo

Tudo fica só neste computador, em `painel/dados/`. A aba **Consumo** do painel mostra US$ de tabela, com os
tokens como detalhe, por origem, por dia e por pedido, que abre em agentes e tarefas. É um equivalente, não
uma cobrança. No painel vale o valor que o próprio Claude informa; no terminal, a conta é pela tabela de
preços em `painel/preco.py` (medida em 09/12/2026). Modelo fora da tabela fica "não medido"; soma com só uma
parte medida é marcada como "parcial".

### Conferência com o `/usage`

Cada conversa no terminal é conferida sozinha: o rodapé do Claude Code mostra, abaixo do seu, o nosso US$,
o do Claude Code (o mesmo do `/usage`) e se bateu em até 2%. A aba mostra a última conferência. Sai "não
conferido", com o motivo, quando não há garantia de que os dois contam a mesma coisa (conversa retomada, por
exemplo). O que não bateu ou nunca foi conferido aparece como "estimado, não conferido".

Chamadas internas que o histórico não guarda (título, resumo de ausência, leitura de páginas, permissões do
modo automático, compactação) entram só no `/usage`: conversa em que elas pesam sai como "não bateu".

No topo da aba fica o custo médio por entrega: cada mudança com merge, somando tudo o que o painel gastou nela,
do plano à revisão. Entrega com custo incompleto (inclusive as feitas pelo terminal ou antes de o painel passar a
ligar o gasto à PR) fica fora da média e é contada ao lado.

### Pedidos do painel

O painel guarda quantos tokens cada pedido gasta, por agente e por tarefa, separados por tipo e modelo,
em `gasto.jsonl`. O que não é de nenhuma tarefa vira "sem tarefa" (o planejamento inteiro, por exemplo).
O que não deu para medir aparece como "não medido"; o que parou no meio é marcado como incompleto.
Pedidos do painel anteriores a esse registro não são contados.

Para saber por que um agente gasta, o mesmo arquivo guarda, a cada acionamento, os passos, o tamanho da conversa
em cada um, as ferramentas usadas e o tamanho do que devolveram; nas leituras, o arquivo do projeto e se foi lido
inteiro ou um trecho. Nunca guarda textos, comandos ou buscas; arquivo de fora vira "outro arquivo". Na aba
**Consumo**, cada agente de um pedido do painel mostra os passos e os 5 itens que mais ocuparam a conversa.

### Terminal e `/build`

Ao abrir, a cada resposta e ao fechar o Claude Code neste projeto, o consumo é copiado sozinho para
`consumo.jsonl`: só números, modelo, data e origem (pasta, branch, agente, tarefa), nunca o texto das conversas.

**É contado:**
- conversas no terminal (sem pedido), coordenação do `/build`, agentes do `/build` e agentes fora dele;
- no `/build`, cada gasto fica no pedido, no agente e na tarefa, ou em "sem tarefa";
- o histórico que o Claude Code ainda guardava, inclusive de pastas antigas da Pandorinha, identificadas à parte
  (outros programas que gravam no mesmo histórico entram junto).

O que já foi registrado continua mesmo que a conversa seja apagada, e nada conta duas vezes. O registro
informa desde quando há dados. O que não deu para medir é marcado como "não medido" ou incompleto, e o que
não dá para ligar a um pedido, como "pedido não identificado".

**Não é contado:** histórico apagado antes deste registro; outros projetos e computadores; os pedidos do painel
(já estão acima); chamadas internas que o Claude Code não guarda no histórico (como dar título à conversa).
Por isso o total pode ficar abaixo do `/usage`.

**Aproximação:** o `/build` termina quando a PR fica esperando o seu merge ou quando você responde "cancelar".
Se ele for largado no meio, o que vier depois na mesma conversa ainda conta como coordenação dele.

## Testes automáticos

Rodam sozinhos em toda PR, na abertura e a cada novo envio. No computador, na pasta do projeto:

```bash
python3 -m unittest discover -s testes
```

Não precisa instalar nada. Eles conferem os relógios, os estados do painel e o bloqueio de merge,
sem mexer no painel real e sem fazer merge ou push. O visual do painel não é testado automaticamente.
Um teste falhando não impede o merge no GitHub: olhe o resultado na PR antes.

## Teste de sucesso

- [ ] O plano veio curto e em linguagem de produto
- [ ] A tela mostrou tarefas, tempos e "Ver resultado"
- [ ] A PR contém o `guia.md` correto
- [ ] Nenhum merge aconteceu sem você
- [ ] O consumo do plano Pro foi aceitável (veja com `/usage`)

## Se algo der errado

Copie a mensagem e cole no Claude Code ou no chat onde a fábrica foi montada.

## Limites desta versão

- Um pedido por vez.
- O tempo total do card é o tempo em que o agente roda, medido automaticamente.
- O tempo de cada tarefa vem do registro feito pelo agente e para quando chega a sua vez.
- O bloqueio de merge evita enganos, mas não é uma barreira de segurança completa.
