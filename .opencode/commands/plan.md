---
description: Create implementation plan with risk assessment
agent: planner
subagent: true
---

# Plan Command

Create a detailed implementation plan for: $ARGUMENTS

## Your Task

1. **Restate Requirements** - Clarify what needs to be built
2. **Identify Risks** - Surface potential issues, blockers, and dependencies
3. **Create Step Plan** - Break down implementation into phases
4. **Confirm Approval** - Proceed only with existing applicable approval for the
   same scope, or obtain explicit user approval before implementation.
   In Chat/E08, approval of the demand covers a derived technical plan only when
   it preserves the approved objective, acceptance criteria, restrictions and
   scope. A changed scope, contradiction or new human decision requires stopping;
   in autonomous E08 report the pending decision to the host as failure.

## Output Format

### Requirements Restatement
[Clear, concise restatement of what will be built]

### Implementation Phases
[Phase 1: Description]
- Step 1.1
- Step 1.2
...

[Phase 2: Description]
- Step 2.1
- Step 2.2
...

### Dependencies
[List external dependencies, APIs, services needed]

### Risks
- HIGH: [Critical risks that could block implementation]
- MEDIUM: [Moderate risks to address]
- LOW: [Minor concerns]

### Estimated Complexity
[HIGH/MEDIUM/LOW with time estimates]

If approval is not already applicable and interaction is available:
**WAITING FOR CONFIRMATION**: Proceed with this plan? (yes/no/modify)

---

**CRITICAL**: Do NOT write code without explicit user approval applicable to the
plan and scope. Outside autonomous E08, request confirmation if it is absent.
