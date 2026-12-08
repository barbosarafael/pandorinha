**Ideia grande:** remover várias tarefas é uma ação única, mas começar várias exige uma fila com aprovação e merge, e é mais seguro entregar e conferir em partes.

1. Remover várias de uma vez. **Você ganha:** marca as tarefas no Backlog e tira todas com uma só confirmação e uma só PR. **Pronta quando:** dá para marcar e desmarcar tarefas; a confirmação mostra os nomes escolhidos; a PR retira só essas tarefas; elas só somem depois do seu merge; o Remover de uma tarefa só continua funcionando.
2. Começar várias em fila. **Você ganha:** marca as tarefas, clica em Começar uma vez e o painel puxa uma após a outra, sem você escolher de novo. **Pronta quando:** a tela mostra a ordem da fila; só uma tarefa fica em andamento por vez, com seu próprio plano e sua própria PR; nada é construído sem o seu ok; a seguinte só começa depois do seu merge da anterior; a fila continua lá se o painel for religado.
3. Controlar a fila. **Você ganha:** tira uma tarefa da fila ou cancela a fila inteira se mudar de ideia. **Pronta quando:** quem sai da fila continua no Backlog; cancelar a fila não interrompe a tarefa já em andamento; se uma tarefa for descartada ou falhar, a fila para, avisa o motivo e espera você decidir entre seguir ou cancelar.

**Como fica na prática** (desenho aproximado, com tarefas de exemplo)

Marcando no Backlog (o botão de começar em grupo chega na entrega 2):
```
[x] Tarefa A                      [Começar] [Remover]
[ ] Tarefa B                      [Começar] [Remover]
[x] Tarefa C                      [Começar] [Remover]

2 marcadas:   [Começar marcadas]  [Remover marcadas]
```

Ao clicar em Remover marcadas:
```
Remover estas 2 tarefas? Só vale após o seu merge.
 - Tarefa A
 - Tarefa C
[Confirmar]  [Voltar]
```

Depois de clicar em Começar marcadas (entregas 2 e 3):
```
Fila                                     [Cancelar fila]
1. Tarefa A   em andamento
2. Tarefa C   esperando       [Tirar da fila]
```

- **Para remover:** você marca, confirma e faz um único merge.
- **Para começar:** o painel mostra o plano da Tarefa A; você aprova, recebe a PR e faz o merge. Só então ele prepara o plano da Tarefa C, e você repete o ok e o merge.
- **O que você economiza:** escolher e começar cada tarefa. As aprovações e os merges continuam um por tarefa.

Na entrega você verá antes e depois. Se a imagem falhar, avisaremos o motivo e que o visual não foi conferido.

**Dúvidas** (suposições que fiz):
- "Começar várias" é fazer uma de cada vez, em fila, e não juntar todas num plano e numa PR só.
- A seleção vale para as tarefas pendentes do Backlog; as entregas das ideias grandes continuam na ordem delas, uma a uma.
- A fila segue a ordem em que as tarefas aparecem no Backlog.
