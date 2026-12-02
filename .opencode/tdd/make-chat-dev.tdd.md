# Evidências: make chat-dev

- Origem: comportamento combinado na conversa, sem arquivo de plano.
- Jornada: atualizar a `main` e iniciar o chat com um único comando.
- RED: `node --test chat/test/make-chat-dev.test.mjs` falhou porque o alvo `chat-dev` não existia (commit `5f1c99e`).
- GREEN: o mesmo comando passou com 2 testes após adicionar o Makefile (commit `cac7e6e`).
- Os testes simulam `git` e `npm`: verificam ordem, argumentos, diretório do npm e interrupção quando o pull falha.
- `npm test` em `chat`: 35 testes passaram.
- `node --experimental-test-coverage --test test/make-chat-dev.test.mjs` em `chat`: 100% de linhas e 85,71% de branches no arquivo de teste. A cobertura do Node não mede o Makefile; não houve execução real de pull ou servidor.
