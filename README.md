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

## Gasto dos pedidos do painel

O painel guarda quantos tokens cada pedido gasta, por agente e por tarefa, separados por tipo e modelo,
sem valor em dinheiro. Fica só neste computador (`painel/dados/gasto.jsonl`) e ainda não aparece na tela.
O que não é de nenhuma tarefa vira "sem tarefa" (o planejamento inteiro, por exemplo). O que não deu para
medir aparece como "não medido"; o que parou no meio é marcado como incompleto.
Não conta o terminal, o `/build` nem pedidos anteriores a este registro.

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
