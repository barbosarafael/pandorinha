# E1-T1 — Revalidação da base e do preflight

## Escopo e base

Revalidação da árvore de `origin/main` em `e86130e` (referência local em
04/12/2026), que contém os PRs #62 e #63. A branch de trabalho anterior do
roadmap tinha a mesma árvore, mas não era descendente dessa referência. Não
foram alterados o lockfile, o workflow de CI nem o preflight. Esta task não
implementa E1-T2/E1-T3.

## Gates locais, na ordem do CI

Ambiente: Python 3.10.12, Node v22.23.3, npm 10.9.9.

| Comando | Resultado observado |
| --- | --- |
| `python3 -m unittest discover -s tests` | exit 0; 116 testes aprovados (121 após o gate de instalação, em 05/12/2026) |
| `npm ci --cache /tmp/opencode/pandorinha-e1-t1-npm-cache-20261204` em `chat` | exit 0; 167 pacotes instalados; 0 vulnerabilidades reportadas |
| `npm test` em `chat` | exit 0; 101 testes aprovados |
| `npm run build` em `chat` | exit 1; `NODE_ENV=development` herdado do ambiente; falha ao gerar `/_global-error` |
| `NODE_ENV=production npm run build` em `chat` | exit 0; compilação, TypeScript e geração das páginas aprovados |

O primeiro build não foi contado como aprovado. A repetição com o ambiente
de produção exigido pelo build passou sem modificar dependências ou código.
O CI vigente usa Node 22 e executa os quatro gates acima; o resultado local
não comprova CI remoto.

## Evidência do bloqueio

`tests/test_e1t2_infrastructure.py` foi executado na suíte Python. Com Docker
e agentes simulados, os testes cobrem Docker ausente/indisponível, imagem ou
volume ausente/inseguro, CLI/configuração/dados ausentes, falha ou timeout do
probe e limpeza não confirmada. Em `test_main_gate_blocks_every_failure_before_developer_or_corrections`,
cada falha mantém a etapa `preparação`, zero rodadas de correção, nenhum PR e
nenhuma chamada ao desenvolvedor, corretor ou clone. O caso positivo confirma
ordem base → preflight → desenvolvedor, parando antes de chamar um provedor.
Os testes também verificam restrições do probe offline e diagnóstico sem
copiar a saída livre. Nenhum modelo real foi chamado.

Após confirmação humana do daemon e do volume operacional pretendidos,
`check_infrastructure()` foi executado diretamente no host autorizado, sem
iniciar `main()`, desenvolvedor, corretor ou provedor: **exit 0**, resultado
`preflight=PASS code=OK`. O probe é offline, limita duração e permissões,
verifica apenas a presença/leitura de CLI, configuração e dados, e confirma
a limpeza do contêiner temporário. Nenhuma saída bruta, credencial ou dado
operacional foi registrado. Isso comprova o preflight neste ambiente
observado, não garante disponibilidade futura: indisponibilidade é bloqueio,
não teste aprovado. Não se atribui aqui aceite funcional, CI remoto ou merge.

## Instalação antes do desenvolvedor

O roadmap exige que instalação ou preflight reprovados impeçam o desenvolvedor.
Antes desta alteração, o `npm ci` só rodava como validação após o desenvolvedor.
Agora `main()` executa, após `check_infrastructure()` e o clone da base,
`install_base()`: `npm ci` em `chat/` sobre uma cópia descartável da base, no
mesmo contêiner restrito das validações (rede apenas para `npm ci`, workspace
somente leitura, sem dados do OpenCode, limite de 600 s). Falha, timeout ou erro
de captura encerra a preparação com `INFRA_INSTALL_FAILED` e mensagem fixa, sem
desenvolvedor, correção ou PR. A saída fica somente em
`validacao-instalacao.log` no diretório privado (0600); os registros em
`validacoes-instalacao.json`. Falha de limpeza do contêiner mantém
`VALIDATION_CLEANUP_FAILED`.

## Dependências verificadas e não verificadas

| Verificado antes do desenvolvedor | Não verificado |
| --- | --- |
| Docker disponível; imagem e volume locais | Validade das credenciais do provedor |
| CLI, configuração e dados do OpenCode (presença/leitura) | Acesso ao modelo |
| `npm ci` de `chat/` a partir do lockfile da base, com rede | Autenticação do `gh` e publicação |
| Árvore local limpa e base sincronizada com a remota | `npm ci` após alterações do desenvolvedor; dependências Python (não há instalação) |

## Limitações

- A preparação passa a incluir um download completo das dependências (até
  600 s), repetido nas validações posteriores; não há cache compartilhado.
- Se gravar o registro privado falhar durante outra falha, esse `OSError` pode
  substituí-la e resultar em `INFRA_INSTALL_FAILED` (comportamento preexistente).
- `VALIDATION_CLEANUP_FAILED` aparece no Chat com a mensagem genérica.
- A falha de `npm ci` após o desenvolvedor não foi alterada por esta task.

## Execução real no host (05/12/2026)

Com confirmação humana, `check_infrastructure()` e `install_base()` foram
executados diretamente no host sobre `git archive` de `HEAD`, sem `main()`,
desenvolvedor, corretor ou provedor: `preflight=PASS code=OK` (0,2 s) e
`install=PASS code=OK` (18,0 s). O registro privado gerado foi apenas
`validacoes-instalacao.json` (0600); a cópia da base não recebeu
`node_modules` nem `.next` e nenhum contêiner `pandorinha-*` permaneceu.
Isso comprova o ambiente observado, não disponibilidade futura.
