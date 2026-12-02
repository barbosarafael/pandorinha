---
description: Apply TDD to relevant code changes
agent: build
subagent: false
---

# TDD Command

Implement the following using strict test-driven development: $ARGUMENTS

Use the existing `tdd-guide` subagent for guidance when appropriate; the
primary agent remains responsible for implementation. Load the local
`tdd-workflow` skill before starting.
Use only for relevant code changes or explicit TDD requests. Preserve existing
mandatory project gates and the approved scope. Coverage figures below are
examples, not additional requirements; enforce thresholds actually required by
the project or approved demand, without installing tools solely for an example.

## TDD Cycle (MANDATORY)

```
RED → GREEN → REFACTOR → REPEAT
```

1. **RED**: Write a failing test FIRST
2. **GREEN**: Write minimal code to pass the test
3. **REFACTOR**: Improve code while keeping tests green
4. **REPEAT**: Continue until feature complete

## Your Task

### Step 1: Define Interfaces (SCAFFOLD)
- Define interfaces and boundaries appropriate to the project's language
- Identify the smallest testable behavior without assuming a stack

### Step 2: Write Failing Tests (RED)
- Write tests that exercise the interface
- Include happy path, edge cases, and error conditions
- For runtime RED, confirm the test executes and fails for the intended
  behavior. For compile-time RED, confirm the new test exercises the missing
  or defective path and compilation fails for that precise reason. Stop on
  setup, dependency or unrelated errors; those do not establish RED.

### Step 3: Implement Minimal Code (GREEN)
- Write just enough code to make tests pass
- No premature optimization
- Run tests - verify they PASS

### Step 4: Refactor (IMPROVE)
- Extract constants, improve naming
- Remove duplication
- Run tests - verify they still PASS

### Step 5: Check Coverage
- Verify any coverage threshold required by the project or approved demand
- Report unavailable measurements and relevant gaps

## Illustrative Coverage Targets (not additional requirements)

| Code Type | Minimum |
|-----------|---------|
| Standard code | 80% |
| Financial calculations | 100% |
| Authentication logic | 100% |
| Security-critical code | 100% |

## Test Types to Include

- **Unit Tests**: Individual functions
- **Edge Cases**: Empty, null, max values, boundaries
- **Error Conditions**: Invalid inputs, network failures
- **Integration Tests**: API endpoints, database operations

---

**MANDATORY**: Tests must be written BEFORE implementation. Never skip the RED phase.
