# Guia rápido da Pandorinha

Você pede, os agentes planejam, constroem, revisam e conferem a segurança. Você aprova o plano, e **só você faz o merge**. Tudo pelo painel; o terminal serve só para ligá-lo.

## 1. Ligar o painel

Em um terminal, entre na pasta do projeto e ligue:

```bash
python3 painel/servidor.py
```

Abra **o endereço com senha** que ele mostrar (`http://localhost:8765/#...`) e deixe o terminal aberto. Não precisa abrir o Claude Code.

- Construir, Aprovar lista, Guardar no Backlog, Começar, Desfazer, Tentar de novo e Tentar atualizar só funcionam na tela aberta pelo endereço com senha. Não a compartilhe.
- A senha muda quando você desliga e liga o painel. Quando ele religa sozinho depois de um merge, a mesma aba continua autorizada.
- Uso só neste computador.

### Avisos no computador

O painel pode avisar quando for a sua vez. No alto da tela, clique em **Ativar avisos** e permita no navegador; depois aparece **Avisos ligados**.

- **Bloqueados:** clique no ícone à esquerda do endereço, permita **Notificações** e recarregue o painel.
- Se nem o botão nem uma dessas mensagens aparecer, o navegador não oferece avisos.

O aviso se chama **Pandorinha: sua vez** e diz o que falta fazer, sem mostrar o texto do pedido. Clicar nele chama o painel. Ele chega quando é preciso:

- aprovar o plano ou decidir a lista;
- ver um agente sem sinal durante a construção;
- fazer o merge da PR;
- ver um bloqueio da Segurança, uma reprovação da revisão, uma falha ou uma interrupção;
- resolver a atualização do painel que não deu certo depois do merge.

Limites:

- O painel precisa estar **ligado e aberto no navegador**. Pode ser em uma aba em segundo plano; com a aba ou o navegador fechado, não há aviso.
- Vale só para pedidos do painel, não para os feitos pelo terminal.
- Não há aviso por celular ou e-mail.
- Não há aviso de plano já aprovado esperando o **Construir**, nem de PR fechada sem merge.
- Em geral, cada situação avisa uma vez só, mesmo que você recarregue a página.

## 2. Pedir

A tela é uma coluna só: **Chat** (onde você pede e decide), **Agora** (só com algo em andamento: as etapas Plano, Construção, Revisão, Segurança e Merge, onde está e quando é **Sua vez**; tarefas, tempos e resultados ficam recolhidos) e **Backlog / Construídos** (o que falta nos marcos e nas ideias guardadas, e o que já teve merge).

Escreva em **O que você quer?** no Chat e clique em **Pedir**. Pedir só planeja, e todo pedido traz o plano (ou a lista) para você decidir. Para anotar uma ideia sem planejar, use [Guardar no Backlog](#guardar-no-backlog).

- Um pedido por vez. Se houver um pedido no meio, o painel não aceita outro.
- O painel só aciona o Claude se confirmar que a conexão é a sua assinatura; senão, explica o motivo. Uso extra pago ligado na conta não é percebido: confira o consumo na sua conta.
- Desligar o painel apaga o pedido ainda não aprovado. O plano aprovado fica guardado só neste computador (`painel/dados/`, fora do Git) até você construir ou cancelar.

### Anexar imagem

No pedido ou no ajuste, clique em **Anexar imagem** ou cole na caixa do Chat. A miniatura aparece antes do envio e o **×** remove.

- Até 3 imagens por pedido, somando os ajustes: PNG, JPG, GIF ou WebP, até 3,7 MB e 8000 pixels de lado.
- Só funciona na tela aberta pelo endereço com senha.
- Planejador, Construtor e Revisor veem as imagens. Elas ficam só no seu computador, nunca no Git nem na PR.
- São apagadas quando o pedido termina ou é cancelado. Em listas, valem só para o planejamento. O **Guardar no Backlog** não aceita imagem.
- Se um ajuste falhar, anexe as imagens dele de novo.

**Começar** em um item do Backlog: a PR já leva o item marcado como feito, e ele sai do Backlog depois do seu merge. Pedido escrito no Chat não marca nada, nem a ideia que virar lista de entregas.

## 3. Aprovar o plano

O plano vem em linguagem de produto, com um desenho da tela (ou "nada muda na tela") e até 3 dúvidas de produto. As decisões técnicas são dos agentes.

- **Aprovar**: só guarda o plano. Nada começa e o placar não muda.
- **Ajustar**: escreva na caixa do Chat o que mudar, envie e receba um novo plano, quantas vezes quiser. Escrever "aprovado" não aprova. Se o ajuste falhar, o plano anterior continua.
- **Cancelar**: apaga o pedido; nada é criado.
- Correção de algo já entregue aparece em destaque e o botão vira **Aprovar: é correção, o placar zera**. Se não for correção, escreva isso na caixa.
- Com o **plano aprovado**, nada começou: você pode copiar, **Cancelar** ou **Construir**.

## 4. Construir

- Se o plano for a próxima entrega de uma lista, **marque a caixa antes** (vem desmarcada). Sem marcar, a lista não muda. Se a entrega anterior ainda não teve merge, o Construir recusa.
- **Construir** só começa com a sua assinatura, as travas de merge e de envio à main ativas, o projeto sem mudanças não salvas e nenhum plano ou agente em curso no terminal. Ele atualiza a main e cria uma branch.
- Em **Agora** aparecem as etapas e, recolhidos, os tempos. Há 1 correção automática.
- **Permissão total:** durante a construção ninguém pede a sua aprovação, e a tela avisa isso. O Construtor e o Revisor alteram arquivos e rodam comandos sem perguntar, **inclusive fora do projeto e nas regras da própria fábrica**. Não há opção para voltar a perguntar. Você continua aprovando o plano e fazendo o merge.
- **Os riscos:** um agente pode apagar ou expor coisas no seu computador, ou contornar os próprios bloqueios, sem você ver antes. A Segurança confere o que mudou no projeto só depois, e não desfaz o que já aconteceu fora dele. Se não aceitar o risco em um pedido, não use **Construir**.
- **O que continua bloqueado, sem clique:** merge e envio à main; enviar a branch e abrir a PR (só o painel faz); a Segurança e o Planejador só leem; a PR só abre com Revisor e Segurança aprovando. São barreiras contra enganos, não uma garantia: **antes de usar, confirme no GitHub que a main está protegida**.
- Enviar a branch e abrir a PR são feitos pelo painel, só com a revisão aprovada e a Segurança liberando.
- **Cancelar** durante a construção para tudo e não apaga nada. Depois que a PR começa a ser aberta, não dá para cancelar.
- Desligar o painel interrompe a construção; o que foi feito fica e nada é retomado sozinho.
- **Sem sinal:** se um agente ficar 10 minutos sem dar sinal, o painel avisa. Nada é cancelado sozinho: espere ou use **Cancelar**.

### Segurança

Depois da aprovação do Revisor, um agente que só lê confere o que mudou: segredos expostos, travas, permissões ou bloqueio de merge afrouxados, comandos perigosos e acesso fora do projeto. Vale também ao guardar lista ou ideia, e no `/build`.

- Problema grave, conferência incompleta ou mudança depois dela mostram **PR NÃO ABERTA**, o motivo e o lugar, sem repetir o segredo. Não há como ignorar.
- **Tentar de novo** (nada é corrigido sozinho): depois de um problema, os commits ainda não enviados são desfeitos (uma vez por bloqueio; se a branch já foi enviada, nada é desfeito e você é avisado), os arquivos ficam, o Construtor corrige e há nova revisão e conferência. Nos outros casos, só revisa e confere de novo. **Encerrar** libera o painel sem apagar a branch.
- Aviso leve aparece em destaque e deixa a PR abrir. Trava afrouxada só vira aviso quando o plano aprovado pede isso claramente; segredo bloqueia sempre.
- **Imagem ou outro arquivo binário** não dá para conferir: a entrega fica como **conferência incompleta** e a PR não abre por aqui, nem tentando de novo.
- É uma ajuda, não uma garantia, e não olha o que já foi entregue antes.

### Quando algo trava

Falha, interrupção (inclusive painel desligado) ou 2ª reprovação mostram **CONSTRUÇÃO PARADA**, onde parou e o motivo. Escolha:

- **Tentar de novo:** continua com o mesmo plano, a mesma branch e o que já foi feito, com as mesmas travas e a mesma permissão total. Depois de reprovação, faz mais uma correção e revisão. A PR só é aberta com a revisão aprovada, e se já houver uma desta branch o painel usa a mesma. Se não puder começar, o painel diz por quê.
- **Cancelar:** libera o painel sem apagar nada. A branch fica; com mudanças não salvas, o projeto continua nela e você precisa resolver antes de construir de novo.

Para mudar o plano depois de uma reprovação, use **Cancelar** e faça um novo pedido. Se o envio funcionar e a PR falhar, a branch pode já estar no GitHub.

## 5. Fazer o merge

No fim, o painel mostra **Esperando o seu merge** com **Abrir PR #N** e, logo abaixo:

- **Parecer:** **PODE APROVAR** ou **NÃO APROVE, porque...**
- **O que mudou:** 2 ou 3 frases sem jargão.
- **ANTES e DEPOIS** da tela, com dados de exemplo; clique para ampliar. Se nada muda, aparece "Nada muda na tela". Se a imagem falhar, aparece o motivo e que **o visual não foi conferido**.
- **Alerta da fábrica:** se aparecer **ATENÇÃO: esta PR altera a própria fábrica**, olhe com cuidado os arquivos listados.
- O commit revisado: confira se é o último da PR e se o endereço aberto é o do seu repositório.

As imagens ficam só no seu computador (nunca no Git ou na PR) e são apagadas no próximo pedido. Hoje a imagem é a do painel.

Os botões só abrem a PR no GitHub: **o merge é seu, lá**. Os agentes nunca fazem merge.

### Depois do merge

Não faça nada: o painel consulta o GitHub a cada poucos segundos.

1. Mostra **MERGE CONFIRMADO. Atualizando o painel...** e atualiza o placar e o avanço da lista.
2. Atualiza o projeto e religa sozinho, no mesmo terminal.
3. A mesma aba recarrega e mostra **Versão nova no ar. PR #N entregue.**, pronta para o próximo pedido.

Se algo não for como esperado:

- **PR ainda aberta:** o painel continua esperando. Nada é contado.
- **PR fechada sem merge:** o painel avisa, não conta nada, e a entrega de lista volta ao que era. Use **Encerrar**.
- **Sem internet ou GitHub fora:** o painel avisa que não conseguiu conferir e tenta de novo sozinho.
- **Não deu para atualizar** (mudanças não salvas, trabalho em curso no terminal, falha ao baixar a versão nova ou versão que não liga): o merge já conta, mas o painel mostra o motivo e não descarta nada. Resolva e use **Tentar atualizar**.
- **Encerrar** antes do merge para de acompanhar aquela PR: o placar conta no próximo pedido e você precisa religar o painel para ver a versão nova.
- Se a tela disser que não consegue receber pedidos, desligue o painel (Ctrl+C), ligue de novo e abra o novo endereço.

O painel só acompanha PRs abertas por ele.

## Desfazer uma entrega

Em **Construídos**, toda entrega ainda não desfeita tem o botão **Desfazer**, tenha a PR vindo do painel ou de fora dele (painel livre e aberto com a senha). Ele pede **Confirmar** ou **Voltar**. Sai só aquela entrega: as posteriores ficam.

- Ao confirmar, o painel prepara a volta, o Revisor (com permissão total) e a Segurança conferem e a PR é aberta. **Nada muda até o seu merge.** PR fechada sem merge mantém a entrega como feita.
- Depois do merge, a entrega aparece como **Desfeita**; se era de uma lista, volta a ser a **Próxima**; item do Backlog marcado por ela volta para lá. O que entrou depois (listas e ideias guardadas) é mantido. O placar não muda.
- Se mudanças posteriores mexeram nos mesmos trechos, o painel recusa, explica e não cria nada. Marcar outros itens como feitos não conta.
- Também não abre PR se a volta mudaria os ajustes ou travas em `.claude`, ou se a revisão ou a Segurança barrar. O painel explica o motivo.
- Não dá para refazer com um clique, desfazer várias de uma vez, resolver conflitos, desfazer o que não aparece em **Construídos**, nem reverter o que foi feito fora do projeto ou os dados só do seu computador.

## Guardar no Backlog

Escreva a ideia no Chat e clique em **Guardar no Backlog** (painel livre e aberto com a senha). Nada é planejado nem construído.

- A ideia entra com o seu texto, em uma linha, na seção **Ideias**, no fim do Backlog. Editar, apagar ou reordenar não dá pelo painel.
- O painel anota a ideia, o Revisor (com permissão total) e a Segurança conferem e a PR é aberta. **Ela só aparece no Backlog depois do seu merge**, já com o botão **Começar**. O placar não muda.
- Se a Segurança bloquear (um segredo no texto, por exemplo), não há nova tentativa: use **Encerrar** e escreva de novo.
- Não guarda texto igual a um item que já está no Backlog ou já foi feito.

## Ideia grande

Pedidos pequenos seguem o caminho normal. Se a fábrica achar a ideia grande, ela propõe de 2 a 7 entregas pequenas, numeradas na ordem de construção, cada uma com o que você ganha e como saber que ficou pronta. Escolha:

- **Aprovar lista**: só guarda a lista, revisa e abre a PR. Nenhuma entrega é construída e o placar não muda. A lista **só vale depois do seu merge**.
- **Ajustar**: escreva na caixa do Chat o que juntar, dividir, tirar ou reordenar.
- **Fazer de uma vez**: vira um plano normal.
- **Cancelar**: nada é criado.

Ao guardar uma lista ou uma ideia valem o acompanhamento, a permissão total e o aviso de fábrica alterada. Se a revisão reprovar, a tela mostra o motivo e a branch, sem PR. Se falhar ou for interrompido, use **Tentar de novo** ou **Cancelar**. A fábrica não edita nem apaga uma lista já guardada.

No fim do painel, em **Backlog** (ou em **Construídos**, quando concluída) aparece cada lista que já teve o seu merge, com as entregas em ordem, marcadas como **Próxima**, **Pendente**, **Em andamento** ou **Feita**. A entrega **Próxima** tem o botão **Começar**, que atualiza o projeto e traz o plano para o seu ok.

- É uma por vez, em ordem. Quando não pode começar, o motivo aparece junto do botão.
- A entrega fica **Em andamento** ao **Construir** e vira **Feita** quando o painel percebe o seu merge. A lista com todas feitas aparece como **Concluída**.
- Cancelar, ou fechar a PR sem merge, faz a entrega voltar ao que era.

O avanço fica só no seu computador (`painel/dados/`), como o placar.

## Placar do M1

A fábrica conta quantos pedidos seguidos saíram sem retrabalho, de 0 a 5. A contagem não aparece mais na tela do painel.

- **Soma 1:** o pedido entregue teve merge. O painel atualiza ao perceber o merge. Cada PR conta uma vez só.
- **Zera:** o pedido corrige algo já entregue. O plano avisa, você confirma ao aprovar, e ele não conta. O placar zera quando a correção tem merge, e a falha corrigida vira um teste.
- **Não soma nem zera:** PR sem merge, pedido cancelado, ideia guardada no Backlog, lista de entregas e correções feitas antes do merge.
- Se não der para confirmar o merge (sem internet, por exemplo), nada se perde: conta depois.
- Correção feita por fora da fábrica não é percebida.

O placar fica guardado só no seu computador (`painel/dados/`): se essa pasta for apagada, ele volta a 0.

## M3 concluído

O M3, do texto ao merge só pelo painel, sem abrir o Claude Code, está concluído. O M4, gostoso de usar, também. O marco atual é o M5, medir e gastar menos (`marcos.md`).
