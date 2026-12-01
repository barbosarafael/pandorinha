# Evidências TDD: resumo de referências

- Origem: demanda do usuário; sem plano externo.
- Jornada: obter contagens de ocorrências e caminhos literais distintos em
  validações bem-sucedidas, sem alterar os diagnósticos ou a saída padrão.
- RED: `python3 -m unittest discover -s tests -p test_e06_file_references.py`
  executou 10 testes, com 4 falhas porque `--summary` não era reconhecida.
- GREEN: o mesmo comando executou 10 testes com sucesso. Os testes verificam
  contagens, repetição, zero, erros, conflito e compatibilidade.
- Suíte: `python3 -m unittest discover -s tests` executou 19 testes com sucesso.
- Cobertura percentual indisponível: `python3 -m coverage --version` informou
  que o módulo `coverage` não está instalado. Não há checkpoints Git.
