---
description: Review code for quality, security, and maintainability
agent: code-reviewer
subagent: true
---

# Code Review Command

Review code changes for quality, security, and maintainability: $ARGUMENTS

## Your Task

1. **Get changed files**: Inspect `git status --short`, staged and unstaged
   diffs, and `git ls-files --others --exclude-standard`. Include relevant
   untracked files while respecting exclusions for sensitive data.
2. **Analyze each file** for issues
3. **Generate structured report**
4. **Provide actionable recommendations**

## Check Categories

Generic size, complexity and style heuristics are signals for investigation,
not automatic blockers. Classify findings by risk, impact, evidence and relevance
to the change; explain the severity and whether each finding blocks. Security,
mandatory requirements and demonstrated serious defects remain blocking.

### Security Issues (CRITICAL)
- [ ] Hardcoded credentials, API keys, tokens
- [ ] SQL injection vulnerabilities
- [ ] XSS vulnerabilities
- [ ] Missing input validation
- [ ] Insecure dependencies
- [ ] Path traversal risks
- [ ] Authentication/authorization flaws

### Code Quality
- [ ] Functions > 50 lines
- [ ] Files > 800 lines
- [ ] Nesting depth > 4 levels
- [ ] Missing error handling
- [ ] console.log statements
- [ ] TODO/FIXME comments
- [ ] Missing JSDoc for public APIs

### Best Practices (MEDIUM)
- [ ] Mutation patterns (use immutable instead)
- [ ] Unnecessary complexity
- [ ] Missing tests for new code
- [ ] Accessibility issues (a11y)
- [ ] Performance concerns

### Style (LOW)
- [ ] Inconsistent naming
- [ ] Missing type annotations
- [ ] Formatting issues

## Report Format

For each issue found:

```
**[SEVERITY]** file.ts:123
Issue: [Description]
Fix: [How to fix]
```

## Decision

- **APROVADO**: No blocking findings and mandatory requirements are met.
- **APROVADO_COM_RESSALVAS**: Only non-blocking reservations remain.
- **BLOQUEADO**: Security, mandatory requirements or demonstrated serious
  defects require correction and a new review.
- **INCONCLUSIVO**: Evidence or scope is insufficient; do not authorize publication.

---

**IMPORTANT**: Never approve code with security vulnerabilities!
