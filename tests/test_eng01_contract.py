import hashlib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class EngineeringProcessContractTests(unittest.TestCase):
    def read(self, path):
        file = ROOT / path
        self.assertTrue(file.is_file(), f"Contrato ausente: {path}")
        return file.read_text(encoding="utf-8")

    def test_root_process_distinguishes_risk_and_sequential_stages(self):
        text = self.read("AGENTS.md")
        for clause in (
            "risco e incerteza", "simples", "complexa",
            "planner → architect → code-reviewer → build/TDD → code-reviewer",
            "sequencialmente", "suposições", "riscos", "escopo",
            "uma única aprovação humana", "sem diff", "Git",
        ):
            with self.subTest(clause=clause):
                self.assertIn(clause, text)

    def test_root_verdicts_corrections_and_publication_boundaries(self):
        text = self.read("AGENTS.md")
        for clause in (
            "APROVADO", "APROVADO_COM_RESSALVAS", "BLOQUEADO",
            "INCONCLUSIVO", "recomendação opcional", "não obriga",
            "duas correções", "host", "sem loops internos",
            "PR publicado com CI aprovado", "merge humano",
            "não garante", "gates obrigatórios",
        ):
            with self.subTest(clause=clause):
                self.assertIn(clause, text)

    def test_process_requires_independent_review_and_testable_behaviors(self):
        text = self.read("AGENTS.md")
        for clause in (
            "revisão independente final em toda demanda simples",
            "tdd-guide", "apoio incremental", "comprovar hipóteses críticas",
            "concorrência", "persistência", "consistência", "cancelamento",
            "recuperação", "comportamentos verificáveis",
            "não enfraqueça testes", "coerência entre código, testes e documentação",
            "gates → PR → CI",
        ):
            with self.subTest(clause=clause):
                self.assertIn(clause, text)

    def test_approved_demand_covers_only_the_in_scope_derived_plan(self):
        text = self.read("AGENTS.md")
        for clause in (
            "plano técnico derivado", "objetivo", "critérios de aceite",
            "decisão material não autorizada", "relate a pendência ao host",
        ):
            with self.subTest(clause=clause):
                self.assertIn(clause, text)
        plan = self.read(".opencode/commands/plan.md")
        self.assertIn("existing applicable approval", plan)
        self.assertIn("new human decision", plan)

    def test_reviewer_classifies_heuristics_contextually(self):
        for path in (".opencode/prompts/agents/code-reviewer.txt",
                     ".opencode/commands/code-review.md"):
            with self.subTest(path=path):
                text = self.read(path)
                for clause in ("signals for investigation", "not automatic blockers",
                               "risk", "impact", "evidence"):
                    self.assertIn(clause, text)
                for verdict in ("APROVADO", "APROVADO_COM_RESSALVAS",
                                "BLOQUEADO", "INCONCLUSIVO"):
                    self.assertIn(verdict, text)

    def test_all_modified_ecc_files_have_recorded_destination_hashes(self):
        provenance = self.read(".opencode/ECC-PROVENANCE.md")
        for path in (".opencode/prompts/agents/code-reviewer.txt",
                     ".opencode/commands/code-review.md", ".opencode/commands/plan.md"):
            with self.subTest(path=path):
                digest = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
                row = next(line for line in provenance.splitlines()
                           if line.startswith(f"| `{path}`"))
                self.assertTrue(row.rstrip().endswith(f"`{digest}` |"))

    def test_discovery_evidence_is_scoped_and_not_behavioral_proof(self):
        text = self.read("docs/m03-e08-fluxo.md")
        for clause in (
            "git archive", "marcador sintético", "sem ferramentas",
            "controle negativo", "AUSENTE", "outro contêiner",
            "code-reviewer", "INCONCLUSIVO", "plano insuficiente",
            "standalone", "não garante obediência", "compactação",
            "teste comportamental completo por categoria",
        ):
            with self.subTest(clause=clause):
                self.assertIn(clause, text)

    def test_reviewer_handles_preimplementation_and_git_absence(self):
        text = self.read(".opencode/prompts/agents/code-reviewer.txt")
        for clause in (
            "pre-implementation", "no diff", "Git is unavailable",
            "assumptions", "risks", "scope", "evidence",
            "APROVADO_COM_RESSALVAS", "optional recommendations",
            "BLOQUEADO", "INCONCLUSIVO",
        ):
            with self.subTest(clause=clause):
                self.assertIn(clause, text)

    def test_e08_documentation_matches_host_ownership_and_limits(self):
        text = self.read("docs/m03-e08-fluxo.md")
        for clause in (
            "revisão antecipada", "sem loops internos",
            "duas correções", "host", "PR publicado com CI aprovado",
            "merge humano", "não garante",
        ):
            with self.subTest(clause=clause):
                self.assertIn(clause, text)

    def test_provenance_records_current_reviewer_hash(self):
        text = self.read(".opencode/ECC-PROVENANCE.md")
        reviewer = ROOT / ".opencode/prompts/agents/code-reviewer.txt"
        digest = hashlib.sha256(reviewer.read_bytes()).hexdigest()
        row = next(line for line in text.splitlines()
                   if line.startswith("| `.opencode/prompts/agents/code-reviewer.txt`"))
        self.assertTrue(row.rstrip().endswith(f"`{digest}` |"))
        self.assertIn("revisão antecipada", text)


if __name__ == "__main__":
    unittest.main()
