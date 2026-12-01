# M02 E05 — Ambiente operacional

A imagem em `docker/Dockerfile` estende a imagem oficial OpenCode 2.4.3
fixada por digest e acrescenta Git e Python. O ECC já está no repositório.
A configuração em `docker/opencode.json` vale apenas dentro da imagem:
permite shell para desenvolvimento e subagentes e edição para `tdd-guide`;
mantém os agentes de planejamento e revisão sem edição. A configuração do host
não foi alterada.

## Uso

Construa a imagem:

```sh
docker build -t pandorinha-e05:local docker
```

Use **uma cópia descartável e sem segredos** do repositório, não seu diretório
pessoal nem um worktree cujo `.git` aponte para o host. Configure a identidade
Git local nessa cópia. O exemplo abaixo usa uma variável de provedor escolhida
para OpenAI, que deve existir no ambiente do usuário antes da execução:

```sh
docker run --rm -it \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL --security-opt no-new-privileges \
  --pids-limit 256 --memory 2g --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=256m \
  --env HOME=/tmp --env OPENAI_API_KEY \
  --mount "type=bind,src=$PWD,dst=/workspace" --workdir /workspace \
  pandorinha-e05:local run --standalone -m openai/SEU_MODELO "SUA DEMANDA"
```

Execute no diretório da cópia, substituindo modelo e demanda por valores
válidos. Para outro provedor, passe somente a variável que ele exige. Não
inclua o valor da chave no comando, em arquivos versionados ou no histórico.
O OpenCode e **os processos de testes no contêiner podem acessar a variável**;
use credencial dedicada e limitada, não a credencial pessoal geral. Não monte
o banco de dados OpenCode, diretórios pessoais, socket Docker ou credenciais
GitHub. O Docker expõe a configuração do contêiner a quem administra o daemon.
O workspace é gravável no host e deve conter apenas dados autorizados. A rede
padrão permite acesso ao provedor e também pode alcançar serviços de rede do
host e da rede local; não use com código não confiável ou serviços sensíveis
acessíveis. O contêiner não é uma fronteira absoluta contra código hostil.

O contêiner e seu `/tmp`, incluindo sessões, desaparecem ao terminar; somente
alterações na cópia montada persistem. Para autenticação OAuth interativa seria
necessário configurar uma conta no contêiner; não há conta configurada por
este projeto. Git remoto, publicação e proteção de merge pertencem ao E07.

## Verificação e limites

- Build da imagem: concluído.
- `python3 -m unittest discover -s tests -p test_e05_container.py`: dois
  testes passaram no host e no contêiner. RED: os dois falharam antes da
  criação dos arquivos; GREEN: passaram depois.
- Em clone temporário montado, com usuário não root, raiz somente leitura,
  capacidades removidas e sem socket Docker: OpenCode 2.4.3 e Python iniciaram;
  criação de arquivo, teste, `git add` e commit local passaram.
- `opencode debug config --standalone` listou a configuração do projeto e
  depois a de `/etc/opencode/opencode.json`. `opencode debug agents
  --standalone` mostrou a última regra de shell como `allow` para `build` e
  os quatro subagentes; edição permaneceu `deny` para `planner`, `architect`
  e `code-reviewer`, e `allow` para `tdd-guide`. Isso não prova que um agente
  executou ferramentas sem aprovação: é necessária uma execução com provedor.
- As credenciais existentes no host são contas armazenadas no banco pessoal;
  nenhuma variável de chave de provedor foi encontrada no ambiente. Nenhum
  banco ou diretório pessoal foi montado. Assim, a chamada ao modelo e a
  validação de permissões efetivas por um agente **não foram executadas**.
  E05 permanece parcial até serem comprovadas com uma credencial apropriada.
- Não há medição de cobertura significativa para a configuração Docker; os
  testes verificam o conteúdo básico e não substituem uma jornada real.

O teste anterior de `bubblewrap` foi uma investigação parcial e não é
pré-requisito da solução Docker. A limitação de proteção da branch observada
no PR é responsabilidade do E07, não bloqueio do E05.
