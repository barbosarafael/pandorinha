#!/bin/sh
# Publicação deliberadamente específica do E07; não executa conteúdo do PR.
set -eu
PATH=/usr/bin:/bin
export PATH
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_CONFIG_COUNT
cd "$(dirname "$0")/.."

test "$(git rev-parse --show-toplevel)" = "$(pwd -P)"
test "$(git branch --show-current)" = "feat/m02-e07-publicacao"
test -z "$(git status --porcelain)"
git -c core.hooksPath=/dev/null -c push.followTags=false push \
  https://github.com/barbosarafael/pandorinha.git \
  HEAD:refs/heads/feat/m02-e07-publicacao
gh pr create --repo barbosarafael/pandorinha \
  --base main --head feat/m02-e07-publicacao \
  --title "E07: CI mínimo e publicação isolada" \
  --body "Implementa CI mínimo e publicação restrita no host após tarefa no Docker. Revisão e merge são humanos. Consulte docs/m02-e07-publicacao.md para evidências e limitações."
