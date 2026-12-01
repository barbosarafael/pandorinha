# Evidência TDD: nome do chat

- Jornada: visualizar o nome “Pandorinha 🐈” no cabeçalho, nas mensagens do assistente e no título da aba.
- RED: `node --test test/chat-name.test.mjs`, executado em `chat/`, falhou porque o cabeçalho ainda exibia “Pandorinha”.
- GREEN: `npm test`, em `chat/`, passou nos 8 testes, incluindo a verificação dos três pontos no código-fonte.
- Build e tipos: `npm run build` passou, incluindo a verificação TypeScript.
- Cobertura: `node --experimental-test-coverage --test test/*.test.mjs` passou com 95,83% de linhas no relatório do Node. Os arquivos TSX são lidos como texto pelo teste e não são contabilizados nessa cobertura; não houve teste em navegador.
- Revisão: checklist local ECC de qualidade, segurança e escopo aplicado aos arquivos alterados. Não foram identificados problemas nas alterações. Não há Git para revisão de diff; os arquivos alterados foram inspecionados diretamente.
