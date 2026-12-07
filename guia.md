# Guia rápido da Pandorinha

Você pede, os agentes planejam, constroem e revisam. Você aprova o plano, e **só você faz o merge**.

## 1. Pedir

Em um terminal, entre na pasta do projeto. Só então ligue o painel com o comando abaixo e abra o endereço que ele mostrar (`http://localhost:8765/#...`):

```bash
python3 painel/servidor.py
```

Em outro terminal, na pasta do projeto, abra o Claude Code:

```bash
claude
```

Digite `/build` seguido do que você quer. Exemplo:

```
/build crie um guia.md explicando como pedir, aprovar e fazer o merge
```

Faça um pedido por vez. Se houver mudanças não salvas no projeto, a fábrica avisa e para.

### Pedir pelo painel

Abra o painel **pelo endereço com senha** que aparece no terminal ao ligá-lo (`http://localhost:8765/#...`). Escreva em **O que você quer?** no topo e clique em **Pedir**. Não precisa abrir o Claude Code. Pedir só planeja, e o plano usa os arquivos como estão na pasta agora (atualize o projeto antes).

- Um por vez: com um plano sendo feito, esperando, aprovado ou em construção no painel, ou esperando no terminal, o painel não aceita outro. O contrário não é bloqueado: o `/build` no terminal não sabe do pedido feito no painel.
- Com o plano na tela, escolha:
  - **Ok**: só guarda o plano. Nada começa e o placar não muda.
  - **Ajustar**: escreva em **Ajuste** o que mudar e receba um novo plano. Se o ajuste falhar, o plano anterior continua.
  - **Cancelar**: apaga o pedido; nada é criado.
- Correção de algo já entregue aparece em destaque e o botão vira **Ok, é correção: o placar zera**. Se não for correção, use **Ajustar**.
- Lista de ideia grande e ideia fora do marco têm decisões próprias (veja abaixo).
- **Plano aprovado:** nada começou. Você pode copiar, **Cancelar** ou **Construir**. O `/build` não reconhece esse plano.
- **Descartar** um pedido do terminal só libera o painel: a sessão no terminal continua.
- O painel só aciona o Claude se confirmar que a conexão é a sua assinatura; senão, explica o motivo. Uso extra pago ligado na conta não é percebido: confira o consumo na sua conta.
- Desligar o painel apaga o pedido ainda não aprovado. O plano aprovado fica guardado só neste computador (`painel/dados/`, fora do Git) até você construir ou cancelar. Depois de atualizar o projeto, desligue (Ctrl+C) e ligue de novo.

### Construir pelo painel

**Ainda não comprovado com um pedido real:** foi ensaiado sem consumo. Só o seu primeiro pedido do texto à PR, conferido por você depois do merge, comprova.

- Se o plano for a próxima entrega de uma lista, **marque a caixa antes** (vem desmarcada). Sem marcar, a lista não muda. Se a entrega anterior ainda não teve merge, o Construir recusa.
- **Construir** só começa com a sua assinatura, as travas de merge e de envio à main ativas, o projeto sem mudanças não salvas e nenhum plano ou agente em curso no terminal. Ele atualiza a main e cria uma branch.
- O painel mostra as etapas e os tempos. Há 1 correção automática.
- **Permissão pendente:** mostra quem pede, a ação exata e o motivo (quando o agente informa). Espera, sem prazo, você clicar **Permitir** ou **Negar**. Toda alteração de arquivo pergunta. O que o projeto já libera na rotina (testar, imagem, salvar) segue sem perguntar; liberações pessoais deste computador não valem aqui. **Leia antes de permitir:** um comando permitido faz o que está escrito nele.
- Construir, Aprovar lista, Guardar em "Depois", Construir mesmo assim, Começar, Tentar de novo, Permitir e Negar só funcionam na tela aberta pelo endereço com senha. A senha muda cada vez que o painel é ligado; não a compartilhe.
- Merge e envio à main continuam bloqueados mesmo que você permita. É uma barreira contra enganos: mantenha a main protegida no GitHub também.
- Enviar a branch e abrir a PR são feitos pelo painel, só com a revisão aprovada.
- **No fim:** parecer, o que mudou, antes e depois, aviso de fábrica alterada e o link da PR. **O merge é seu, no GitHub.** Use **Encerrar** para liberar o painel.
- **Cancelar** durante a construção para tudo e não apaga nada. Depois que a PR começa a ser aberta, não dá para cancelar.
- Desligar o painel interrompe a construção; o que foi feito fica e nada é retomado sozinho.
- **Sem sinal:** se um agente ficar 10 minutos sem dar sinal, sem permissão pendente, o painel avisa. Nada é cancelado sozinho: espere ou use **Cancelar**.

#### Quando algo trava

Falha, interrupção (inclusive painel desligado) ou 2ª reprovação mostram **CONSTRUÇÃO PARADA**, onde parou e o motivo. Escolha:

- **Tentar de novo:** continua com o mesmo plano, a mesma branch e o que já foi feito, com as mesmas travas e permissões. Depois de reprovação, faz mais uma correção e revisão. A PR só é aberta com a revisão aprovada, e se já houver uma desta branch o painel usa a mesma. Precisa do endereço com senha. Se não puder começar, o painel diz por quê.
- **Cancelar:** libera o painel sem apagar nada. A branch fica; com mudanças não salvas, o projeto continua nela e você precisa resolver antes de construir de novo.

Para mudar o plano depois de uma reprovação, use **Cancelar** e faça um novo pedido. Se o envio funcionar e a PR falhar, a branch pode já estar no GitHub.
- A tela é a de quando o painel foi ligado: para ver uma versão nova, desligue e ligue.
- Não use o `/build` no terminal enquanto o painel constrói: os dois mexem na mesma pasta.

### Ideia fora do marco

Se o pedido não aproxima o marco atual (`marcos.md`), a fábrica avisa e abre uma PR que guarda a ideia na lista **Depois**, depois de o revisor conferir que só o `marcos.md` mudou. Faça o merge dela para guardar. Para construir agora, responda `construir mesmo assim` e feche essa PR sem merge. Guardar a ideia ainda pode pedir permissão.

**Pelo painel:** a tela mostra **FORA DO MARCO** e o motivo, e começa sozinha a guardar a ideia, pedindo as permissões. No fim aparecem **Abrir PR**, **Encerrar** e **Construir mesmo assim**. Só esse último libera o plano (ou a lista) para a sua decisão; nada é construído sem ele. Se não der para começar (por exemplo, há mudanças não salvas), a tela diz por quê e oferece **Guardar em "Depois"** ou **Cancelar**. Se o pedido foi feito em uma tela sem a senha, nada começa sozinho.

### Ideia grande

Pedidos pequenos seguem o caminho normal. Se a fábrica achar a ideia grande, ela avisa e propõe de 2 a 7 entregas pequenas, numeradas na ordem de construção, cada uma com o que você ganha e como saber que ficou pronta. Responda no Claude Code:

- `ok`: a fábrica confere a lista e abre uma PR que só traz a lista (pasta `entregas/`). Ela **só vale depois do seu merge**, e a fábrica para aí.
- `ajustar ...`: juntar, dividir, tirar ou reordenar. A lista inteira aparece de novo.
- `cancelar`: nada é guardado.
- `fazer de uma vez`: sem dividir; você recebe um plano normal para aprovar.

**Pelo painel:** a lista aparece com **Cancelar**, **Fazer de uma vez** (vira um plano normal), **Ajustar** (escreva em **Ajuste** o que juntar, dividir, tirar ou reordenar) e **Aprovar lista**. Aprovar só guarda a lista, revisa e abre a PR: nenhuma entrega é construída e o placar não muda. Cancelar não cria nada.

Ao guardar uma lista ou uma ideia pelo painel valem o acompanhamento, as permissões e o aviso de fábrica alterada. Se a revisão reprovar, a tela mostra o motivo e a branch, sem PR. Se falhar ou for interrompido, use **Tentar de novo** ou **Cancelar**.

Guardar a lista não constrói nada, e a fábrica não edita uma lista já guardada. Listas anteriores não são apagadas. Guardar a lista ainda pode pedir permissão. Se a ideia também estiver fora do marco, vale primeiro o caminho acima.

No fim do painel, a área **Ideias grandes** mostra cada lista que já teve o seu merge, com as entregas em ordem. Uma lista recém-mergeada aparece depois que você atualizar o projeto (`git switch main && git pull`). Sem nenhuma, a área diz "Nenhuma ideia grande aprovada ainda.". Se o painel já estava ligado antes desta novidade, desligue (Ctrl+C) e ligue de novo.

Para construir, peça no `/build` a **próxima entrega** da lista (se houver mais de uma lista com pendências, a fábrica pergunta qual). É uma por vez, em ordem, e o plano vem para o seu ok como sempre. No painel, cada entrega aparece como **Próxima**, **Pendente**, **Em andamento** (depois do ok) ou **Feita**:

- Só vira **Feita** quando o pedido seguinte confirma o seu merge. Sem confirmação, nada muda. A lista com todas feitas aparece como **Concluída**.
- Cancelar, ou fechar a PR sem merge (conferido no pedido seguinte), faz a entrega voltar ao que era.
- Com uma entrega aguardando merge, a fábrica só avisa e não começa outra.

**Pelo painel:** a entrega **Próxima** tem o botão **Começar** (ao lado de **Copiar comando**). Ele atualiza a main, confere os merges, mostra o placar e traz o plano normal da entrega para o seu ok. A entrega só fica **Em andamento** ao **Construir**, e volta a pendente se você cancelar. É uma por vez: quando não pode começar, o motivo aparece junto do botão. O painel não percebe o merge sozinho: a entrega já mergeada é confirmada quando você clica em **Começar** na seguinte.

O avanço fica só no seu computador (`painel/dados/`), como o placar.

## 2. Aprovar

O plano vem em linguagem de produto, com um desenho da tela (ou "nada muda na tela") e até 3 dúvidas de produto. As decisões técnicas são dos agentes.

Leia o plano e responda:

- `ok`: o plano está certo, pode construir.
- `ajustar ...`: diga o que mudar. Você recebe um novo plano para avaliar.
- `cancelar`: o pedido para aqui.

Testar, gerar imagem, salvar (commit), enviar a branch e abrir a PR não pedem permissão. Salvar e abrir a PR passam por um atalho fechado (`painel/rotina.py`), que só aceita mensagem e arquivos, ou título e texto. Os comandos soltos `git add`, `git commit` e `gh pr create` não são liberados. Editar arquivos, inclusive o visual do painel, não é liberado: o Claude Code pode perguntar, conforme o modo em que está. Mudar as regras da fábrica (instruções, agentes, permissões) pede seu ok. Outras ações, como criar ou trocar de branch, ainda podem perguntar. **Leia cada pedido antes de aceitar.**

### Se a revisão não passar

Na 1ª reprovação, a fábrica faz 1 correção automática e revisa de novo. Na 2ª reprovação, ela mostra os motivos e para, e o painel mostra "decidir sobre a revisão". Responda no Claude Code:

- `tentar de novo`: mais uma correção e revisão. Se reprovar, a fábrica pergunta outra vez.
- `ajustar o plano`: diga o que mudar. Você recebe um novo plano e precisa aprová-lo. O trabalho segue na mesma branch e a contagem de reprovações volta a zero.
- `cancelar`: nenhuma PR é aberta, a branch fica guardada e o projeto volta para a main.

Se ao cancelar houver mudanças não salvas ou a troca para a main falhar, a fábrica avisa e não descarta nada: a branch fica guardada. Antes de rodar `git switch main`, confira a situação com `git status` e peça ajuda no Claude Code.

A PR só é aberta depois que o revisor aprova.

## 3. Fazer o merge

Na sua vez, o painel mostra (no pedido pelo terminal ou pelo painel):

- **Parecer:** **PODE APROVAR** ou **NÃO APROVE, porque...**
- **O que mudou:** 2 ou 3 frases sem jargão.
- **ANTES e DEPOIS** da tela, com dados de exemplo; clique para ampliar. Se nada muda, aparece "Nada muda na tela". Se a imagem falhar, aparece o motivo e que **o visual não foi conferido**.

As imagens ficam só no seu computador (nunca no Git ou na PR) e são apagadas no próximo pedido. Hoje a imagem é a do painel. Reprovado não tem botão de PR. O parecer só vale se as imagens forem do mesmo commit revisado.

Com a revisão aprovada, você recebe o link da PR. Abra e confira:

- **Mudanças:** é o que você pediu e aprovou?
- **Parecer:** o que o revisor concluiu e apontou?
- **Alerta da fábrica:** se aparecer **ATENÇÃO: esta PR altera a própria fábrica**, olhe com cuidado os arquivos listados.

O parecer aparece no painel e no Claude Code. O alerta aparece nos dois, junto com o link da PR.

### Botão no painel

Na sua vez do merge, o painel mostra **Abrir PR #N para mergear**. O botão só abre a PR no GitHub, em nova aba: **ele não faz o merge**.

- Junto dele aparece o commit revisado. Confira se é o último da PR e se o endereço aberto é o do seu repositório.
- Se a PR altera a própria fábrica, o painel destaca os arquivos.
- Se aparecer "link indisponível, use o do terminal", use o link mostrado no Claude Code.
- O botão some em um novo pedido ou fora da vez do merge.
- O painel não detecta o merge: o aviso continua na tela mesmo depois dele. Siga os passos abaixo.

Se estiver tudo certo, faça o merge no GitHub. Os agentes nunca fazem merge.

Depois do merge, saia do Claude Code, atualize o projeto e abra o Claude Code de novo:

```bash
git switch main && git pull
claude
```

## 4. Placar do M1

O topo do painel mostra quantos pedidos seguidos saíram sem retrabalho, de 0 a 5.

- **Soma 1:** o pedido entregue teve merge. A fábrica confere no GitHub no começo do pedido seguinte, então o número não muda na hora do merge. Cada PR conta uma vez só.
- **Zera:** o pedido corrige algo já entregue. O plano avisa, você confirma ao aprovar, e ele não conta. O placar zera quando a correção tem merge, e a falha corrigida vira um teste.
- **Não soma nem zera:** PR sem merge, pedido cancelado, ideia guardada em "Depois", lista de entregas e correções feitas antes do merge.
- Se não der para confirmar o merge (sem internet, por exemplo), nada se perde: conta em um próximo pedido.
- Correção feita por fora da fábrica não é percebida.

O placar fica guardado só no seu computador (`painel/dados/`): se essa pasta for apagada, ele volta a 0.
