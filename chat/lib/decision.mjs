// Desfecho "decisão necessária" (E2-T1b): única exceção a motivos fixos, a
// pergunta do modelo é texto não confiável exibido somente como texto puro.
export const DECISION = "decisão necessária";
export const DECISION_REASON = "Execução interrompida: decisão necessária.";
export const DECISION_STAGES = ["implementação", "revisão", "testes"];
export const QUESTION_LIMIT = 1000;

// Mesmas regras do host (scripts/run_e08.py): remove controles C0/C1 (exceto \n),
// bidi e invisíveis; o limite conta code points, como len() no Python.
const unsafe = /[\x00-\x09\x0b-\x1f\x7f-\x9f\u061c\u200e\u200f\u2028\u2029\u202a-\u202e\u2066-\u2069\ufeff]/g;

export function sanitizeQuestion(value) {
  if (typeof value !== "string") return null;
  const question = value.replace(unsafe, "").trim();
  return question && [...question].length <= QUESTION_LIMIT ? question : null;
}
