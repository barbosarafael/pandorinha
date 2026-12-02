# Títulos contextuais: evidência TDD

Jornadas derivadas da demanda: preparar um título descritivo junto à demanda,
editá-lo antes de aprovar e transmitir exatamente o título aprovado ao E08;
impedir títulos inválidos no cliente e no servidor.

- RED: `cd chat && node --test test/demand.test.mjs test/execution.test.mjs`
  executou os novos testes e falhou por ausência de título na preparação e de
  validação/transmissão do título na execução.
- GREEN: o mesmo comando passou 13 testes após a implementação. Os testes
  verificam título na resposta existente, rejeição de valores vazios, longos,
  com quebras ou NUL, e transmissão de título iniciado por hífen.
- A validação é compartilhada pela interface e pelo backend. A publicação e
  o CI remoto são responsabilidade do host, não demonstrados aqui.
- Não há meta adicional de cobertura para esta demanda; a medição de cobertura
  não foi executada.
