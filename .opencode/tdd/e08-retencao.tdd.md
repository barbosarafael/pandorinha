# Retenção de relatórios E08 — evidência TDD

Jornadas derivadas da solicitação: consultar os relatórios locais de cada
tentativa por execução, limitar a retenção e manter dados livres fora do chat.

- RED: `python3 -m unittest discover -s tests -p test_e08_retention.py -v`
  executou três testes, falhando pela ausência de `ReportArchive`.
- GREEN: o mesmo comando passou; a versão final tem seis testes, incluindo
  integração com `main()` e Docker/publicação simulados: três falhas reais para
  o controlador, duas correções, relatórios distintos e nenhuma publicação.
- A suíte Python passou com 39 testes; a do chat, com 32. Os testes existentes
  do chat verificam sanitização de motivos e acesso limitado à sessão.
- Build e TypeScript do chat passaram. Cobertura Python não foi medida:
  `python3 -m coverage --version` indicou que o módulo não está instalado.
  O runner nativo Node informou 98,32% de linhas no conjunto reportado
  (inclui testes); em `execution.mjs`, 89,22% de linhas e 60% de funções.
- Não houve execução de modelo real; interrupções abruptas, falta de espaço e
  concorrência hostil de processos do mesmo usuário não foram validadas.
  Resultados históricos reconstruídos de sessões não comprovam UUID original.
