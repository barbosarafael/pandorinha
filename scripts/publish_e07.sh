#!/bin/sh
# Publicador no host: não executa código da árvore a publicar nem faz merge.
set -eu
PATH=/usr/bin:/bin
export PATH
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_CONFIG_COUNT
branch=$1
base=$2
title=$3
body=$4
test "$(git branch --show-current)" = "$branch"
test "$branch" != main
git check-ref-format --branch "$branch" >/dev/null
git check-ref-format --branch "$base" >/dev/null
test -z "$(git status --porcelain)"
git remote add origin https://github.com/barbosarafael/pandorinha.git
existing=$(git ls-remote --heads https://github.com/barbosarafael/pandorinha.git "refs/heads/$branch")
if test -n "$existing"; then
  echo "Branch remota já existe; publicação interrompida." >&2
  exit 1
fi
git -c core.hooksPath=/dev/null -c push.followTags=false push \
  --force-with-lease="refs/heads/$branch:" \
  https://github.com/barbosarafael/pandorinha.git "HEAD:refs/heads/$branch"
gh pr create --repo barbosarafael/pandorinha --base "$base" --head "$branch" \
  --title "$title" --body "$body"
