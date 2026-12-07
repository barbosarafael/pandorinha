# Guia rápido da Pandorinha

Você pede, os agentes planejam, constroem e revisam. Você aprova o plano, e **só você faz o merge**.

## 1. Pedir

Em um terminal, entre na pasta do projeto. Só então ligue o painel com o comando abaixo e abra http://localhost:8765:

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

## 2. Aprovar

Leia o plano e responda:

- `ok`: o plano está certo, pode construir.
- `ajustar ...`: diga o que mudar. Você recebe um novo plano para avaliar.
- `cancelar`: o pedido para aqui.

Durante o trabalho, o Claude Code pode pedir permissão para editar arquivos, fazer commit ou enviar a branch. **Leia cada pedido antes de aceitar.**

### Se a revisão não passar

Na 1ª reprovação, a fábrica faz 1 correção automática e revisa de novo. Na 2ª reprovação, ela mostra os motivos e para, e o painel mostra "decidir sobre a revisão". Responda no Claude Code:

- `tentar de novo`: mais uma correção e revisão. Se reprovar, a fábrica pergunta outra vez.
- `ajustar o plano`: diga o que mudar. Você recebe um novo plano e precisa aprová-lo. O trabalho segue na mesma branch e a contagem de reprovações volta a zero.
- `cancelar`: nenhuma PR é aberta, a branch fica guardada e o projeto volta para a main.

Se ao cancelar houver mudanças não salvas ou a troca para a main falhar, a fábrica avisa e não descarta nada: a branch fica guardada. Antes de rodar `git switch main`, confira a situação com `git status` e peça ajuda no Claude Code.

A PR só é aberta depois que o revisor aprova.

## 3. Fazer o merge

Com a revisão aprovada, você recebe o link da PR. Abra e confira:

- **Mudanças:** é o que você pediu e aprovou?
- **Parecer:** o que o revisor concluiu e apontou?
- **Alerta da fábrica:** se aparecer **ATENÇÃO: esta PR altera a própria fábrica**, olhe com cuidado os arquivos listados.

O parecer e o alerta aparecem no Claude Code, junto com o link da PR.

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
