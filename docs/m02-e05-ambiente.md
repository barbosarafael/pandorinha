# M02 E05 — Ambiente operacional

A imagem em `docker/Dockerfile` estende a imagem oficial OpenCode 2.4.3
fixada por digest e acrescenta Git e Python. Também copia Node.js 22 e npm
da imagem oficial Node Alpine 3.24 fixada por digest. O ECC já está no repositório.
A configuração em `docker/opencode.json` vale apenas dentro da imagem:
permite shell para desenvolvimento e subagentes e edição para `tdd-guide`;
mantém os agentes de planejamento e revisão sem edição. A configuração do host
não foi alterada.

## Uso

Construa a imagem:

```sh
docker build -t pandorinha-e05:local docker
```

Para autenticar ChatGPT Plus sem montar o HOME nem copiar o banco pessoal,
crie um volume Docker exclusivo. Este exemplo o inicializa uma única vez para
o usuário atual; **não execute a inicialização sobre um volume existente**:

```sh
docker volume create --label project=pandorinha --label purpose=e05-opencode-auth pandorinha-e05-opencode-data
docker run --rm --read-only --cap-drop ALL --cap-add CHOWN \
  --mount type=volume,src=pandorinha-e05-opencode-data,dst=/data,volume-nocopy \
  --entrypoint chown pandorinha-e05:local "$(id -u):$(id -g)" /data
```

Em um terminal interativo, execute:

```sh
docker run --rm -it \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL --security-opt no-new-privileges \
  --pids-limit 256 --memory 2g --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=256m \
  --env HOME=/tmp --env XDG_DATA_HOME=/data \
  --mount type=volume,src=pandorinha-e05-opencode-data,dst=/data,volume-nocopy \
  pandorinha-e05:local auth login openai --standalone
```

Escolha o método de login ChatGPT/Codex por código de dispositivo e siga as
instruções exibidas no terminal e no navegador. Não compartilhe códigos,
tokens ou links de autenticação. Na ausência de método por código, um fluxo
que dependa de callback em `localhost` pode exigir encaminhamento de porta.

O banco independente fica em `/data/opencode/opencode.db` no volume, que
deve ser montado no mesmo caminho nas execuções posteriores. Ele contém
credenciais e pode conter sessões; não o inclua no Git nem o compartilhe.
O volume é persistente após a remoção do contêiner. O administrador do daemon
Docker e processos executados dentro do contêiner podem acessar os dados,
inclusive os tokens: use apenas código confiável e proteja a conta. A rede
padrão também pode alcançar serviços do host e da rede local.

Para executar tarefas, use uma cópia descartável e sem segredos do repositório,
não o diretório pessoal nem um worktree cujo `.git` aponte para o host. Monte
essa cópia em `/workspace` com o mesmo volume de dados, sem socket Docker ou
credenciais GitHub. O workspace é gravável no host; o contêiner não é uma
fronteira absoluta contra código hostil. Git remoto, publicação e proteção de
merge pertencem ao E07.

## Verificação e limites

- Build da imagem: concluído.
- `python3 -m unittest discover -s tests -p test_e05_container.py`: dois
  testes passaram no host e no contêiner. RED: os dois falharam antes da
  criação dos arquivos; GREEN: passaram depois.
- Em clone temporário montado, com usuário não root, raiz somente leitura,
  capacidades removidas e sem socket Docker: OpenCode 2.4.3 e Python iniciaram;
  criação de arquivo, teste, `git add` e commit local passaram. Essas
  operações Git foram executadas diretamente no contêiner, não pelo agente.
- `opencode debug config --standalone` listou a configuração do projeto e
  depois a de `/etc/opencode/opencode.json`. `opencode debug agents
  --standalone` mostrou a última regra de shell como `allow` para `build` e
  os quatro subagentes; edição permaneceu `deny` para `planner`, `architect`
  e `code-reviewer`, e `allow` para `tdd-guide`. Isso não prova que um agente
  executou ferramentas sem aprovação; a execução abaixo comprova uma jornada
  específica, não todas as possíveis operações.
- Foi criado o volume independente `pandorinha-e05-opencode-data`; com ele,
  `opencode debug paths db` apontou para `/data/opencode/opencode.db` e
  `opencode auth list --standalone` informou que não havia integrações
  autenticadas. Nenhum banco ou diretório pessoal foi montado.
- Após login manual no volume independente, `auth list --standalone` confirmou
  OpenAI armazenado. Uma única tarefa mínima foi executada com
  `opencode run --standalone --model openai/gpt-6.1-terra --format json`, sem
  `--auto`, em clone temporário com o volume autenticado e sem HOME do host.
  O agente criou dois arquivos Python em uma subpasta descartável do workspace
  e executou `python3 -m unittest test_e05_smoke`: **1 teste, OK**, saída 0.
  Não houve intervenção ou aprovação humana durante a tarefa.
- Antes de usar a subpasta do workspace, o agente tentou criar os arquivos em
  `/tmp/opencode`; duas chamadas foram negadas por `external_directory`.
  Ele mudou de local e concluiu a mesma tarefa autonomamente. A negativa prova
  essa restrição específica, não uma garantia geral contra código hostil.
- Não há medição de cobertura significativa para a configuração Docker; os
  testes verificam o conteúdo básico e não substituem uma jornada real.

O teste anterior de `bubblewrap` foi uma investigação parcial e não é
pré-requisito da solução Docker. A limitação de proteção da branch observada
no PR é responsabilidade do E07, não bloqueio do E05.
