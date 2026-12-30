---
description: Restate requirements, assess risks, and create step-by-step implementation plan. WAIT for user CONFIRM before touching any code.
---
<!-- provenance: ported from https://github.com/affaan-m/ECC/blob/f8070dd640f22d5f5e0469001e3883d167bb5e42/commands/plan.md (2026-05-12); adapted: plans go to .plans/, runs inline by default, input modes and PRD failure handling defined, per-milestone plan filenames, PRD milestone update moved after confirmation -->

# Plan Command

This command creates a comprehensive implementation plan before writing any code. It accepts free-form text or a path to a markdown file.

Run inline by default.

Arguments: $ARGUMENTS

## When to Use

Use `/plan` when:
- Starting a new feature
- Making significant architectural changes
- Working on complex refactoring
- Multiple files/components will be affected
- Requirements are unclear or ambiguous

## How It Works

The assistant will:

1. **Analyze the request** and restate requirements in clear terms
2. **Select the input mode** from the table below
3. **Ground the plan** in relevant codebase patterns when the repo is available
4. **Break down the work** into tasks or phases with specific, actionable steps and validation commands
5. **Identify dependencies** between components
6. **Assess risks** and potential blockers
7. **Estimate complexity** (Small/Medium/Large)
8. **Present the plan** (inline or as a `.plans/` artifact) and WAIT for your explicit confirmation

## Input Modes

| Input | Mode | Behavior |
|---|---|---|
| An existing path ending in `.prd.md` | PRD artifact mode | Read the PRD, select the next `pending` milestone, and write `.plans/{kebab-case-name}-{kebab-case-milestone}.plan.md` |
| An existing `.md` file directly under `.claude/PRPs/prds/` | PRD artifact mode (back-compat) | Same as above using the legacy `Implementation Phases` table; read without migrating its path |
| Any other existing file path | Reference mode | Read the file as context and produce an inline plan |
| Free-form text | Conversational mode | Produce an inline plan |
| Empty input | Clarification mode | Ask what should be planned |

Classify the argument before entering a mode. Trim surrounding whitespace and strip one pair of matching surrounding quotes if present. Treat the argument as a path argument only when it is a single token with no whitespace and either contains `/` or ends in `.md` (case-sensitive). A path argument that does not exist or cannot be read is a stop-and-report case: do not guess a nearby path and do not fall back to conversational mode. When the path exists, PRD artifact mode applies if it ends in `.prd.md` or is an existing `.md` file directly inside `.claude/PRPs/prds/`; any other existing path is Reference mode. Free-form text that merely mentions a path is conversational mode only when the whole argument is not a path argument.

`{kebab-case-name}` is the PRD file's basename with a final `.prd.md` or `.md` removed, lowercased, with each run of non-alphanumeric characters replaced by a single hyphen and leading/trailing hyphens trimmed. `{kebab-case-milestone}` applies the same normalization to the selected milestone or phase name from the PRD.

In PRD artifact mode, create `.plans/` at the repository root if needed. If the PRD has a `Delivery Milestones` table, select the first row whose status cell is `pending`, in table order. Otherwise, if it has a legacy `Implementation Phases` table, select the first row whose `Status` cell is `pending`, in table order; rows marked `in-progress` or `complete` are skipped. A row is selectable only when its status cell is exactly `pending` after trimming whitespace. Do not edit the PRD yet.

### Stop and Report

Stop and report the exact problem without editing any files when:
- the argument is a path argument but the path does not exist or cannot be read
- the PRD has neither a `Delivery Milestones` table nor a legacy `Implementation Phases` table
- the PRD has no selectable `pending` row
- a `Delivery Milestones` table has no `Plan` column
- a legacy `Implementation Phases` table has no `Status` or `PRP Plan` column
- `.plans/` cannot be created
- the target plan file already exists — stop and ask before overwriting it; only overwrite after the user says yes

## Pattern Grounding

Before writing the plan, search the codebase for conventions the implementation should mirror. Capture the top example for each relevant category with file references:

| Category | What to capture |
|---|---|
| Naming | File, function, type, command, or script naming in the affected area |
| Error handling | How failures are raised, returned, logged, or handled gracefully |
| Logging | Levels, format, and what gets logged |
| Data access | Repository, service, query, or filesystem patterns |
| Tests | Test file location, framework, fixtures, and assertion style |

If no similar code exists, state that explicitly. Do not invent a pattern.

## PRD Artifact Output

When called in PRD artifact mode, write the plan to `.plans/{kebab-case-name}-{kebab-case-milestone}.plan.md` using this structure. `{Feature Name}` is the selected milestone or phase name in PRD artifact mode, or a short title derived from the request in conversational and reference modes.

````markdown
# Plan: {Feature Name}

**Source PRD**: {path}
**Selected Milestone**: {milestone or phase name}
**Complexity**: {Small | Medium | Large}

## Summary
{2-3 sentences}

## Patterns to Mirror
| Category | Source | Pattern |
|---|---|---|
| Naming | `path:line` | {short description} |
| Errors | `path:line` | {short description} |
| Tests | `path:line` | {short description} |

## Files to Change
| File | Action | Why |
|---|---|---|
| `path` | CREATE / UPDATE / DELETE | {reason} |

## Tasks
### Task 1: {name}
- **Action**: {what to do}
- **Mirror**: {pattern to follow}
- **Validate**: {command that proves correctness}

## Validation
```bash
{project-specific validation commands}
```

## Risks
| Risk | Likelihood | Mitigation |
|---|---|---|

## Acceptance
- [ ] All tasks complete
- [ ] Validation passes
- [ ] Patterns mirrored, not reinvented
````

After writing the artifact, report its path. Apply the PRD update (milestone or legacy phase) only after confirmation (see Confirmation Gate).

## Example Usage

```
User: /plan Add rate limiting to the public API

Assistant:
# Plan: Rate Limiting for the Public API

**Complexity**: Medium

## Summary
Add per-API-key rate limiting to protect the public endpoints. Requests over the limit receive 429 responses with a Retry-After header.

## Patterns to Mirror
| Category | Source | Pattern |
|---|---|---|
| Naming | `src/api/routes.ts:12` | Routes use `<resource>.<action>` handler names |
| Errors | `src/api/errors.ts:40` | Errors are thrown as `HttpError(status, message)` |
| Tests | `test/api/routes.test.ts:8` | Supertest against the app with per-test fixtures |

## Files to Change
| File | Action | Why |
|---|---|---|
| `src/api/middleware/rateLimit.ts` | CREATE | Token-bucket limiter keyed by API key |
| `src/api/app.ts` | UPDATE | Register the middleware for public routes |
| `test/api/rateLimit.test.ts` | CREATE | Cover under-limit, over-limit, and reset behavior |

## Tasks
### Task 1: Rate limit middleware
- **Action**: Implement a token-bucket limiter keyed by API key
- **Mirror**: `HttpError` usage in `src/api/errors.ts`
- **Validate**: `npm test -- rateLimit`

### Task 2: Wire into the app
- **Action**: Register the middleware on public routes and add `Retry-After`
- **Mirror**: Middleware registration in `src/api/app.ts`
- **Validate**: `npm test`

## Validation
```bash
npm test
```

## Risks
| Risk | Likelihood | Mitigation |
|---|---|---|
| Limit chosen too low blocks legitimate clients | Medium | Make limits configurable per key; document defaults |
| In-memory store resets on deploy | High | Accept for v1 or use the shared store pattern in `src/cache.ts` |

## Acceptance
- [ ] All tasks complete
- [ ] Validation passes
- [ ] Patterns mirrored, not reinvented

**WAITING FOR CONFIRMATION**: Proceed with this plan? (yes/no/modify)
```

## Confirmation Gate

**CRITICAL**: This command will **NOT** write any code and will **NOT** edit the PRD until the user explicitly confirms the plan with "yes" or "proceed" or another clear affirmative.

- **Affirmative** ("yes", "proceed", "go ahead"): begin implementation. In PRD artifact mode, first update only the selected row: in a `Delivery Milestones` table change its status from `pending` to `in-progress` and set its `Plan` cell to the generated plan path; in a legacy `Implementation Phases` table change its `Status` cell from `pending` to `in-progress` and set its `PRP Plan` cell to the generated plan path.
- **Rejection** ("no", "cancel", "stop"): end the command without writing code. Delete the plan artifact this run wrote (if any) and leave the PRD and every other file unchanged, so a rejected plan does not linger or block the next run.
- **Changes** ("modify: [changes]", "different approach: [alternative]", "skip task 2 and do task 3 first", or a conditional approval like "yes, if ..."): revise the plan (rewrite the artifact in PRD artifact mode) and WAIT for confirmation again. Do not write code or edit the PRD.
- **Anything else** (a question, partial approval, or an unclear reply): treat it as not confirmed. Answer the question or ask for clarification, write no code, edit no PRD, and WAIT again.

## Integration with Other Commands

After planning:
- Use the `tdd-guide` agent to implement with test-driven development
- Use `/review-pr` to review the completed implementation
- Use the `pr-review-fix-loop` skill to run an iterative review-and-fix loop on a pull request

## Optional Planner Agent

This library ships a `planner` agent (`agents/planner.md`). Do not call a subagent by default; this keeps `/plan` usable whether or not the `planner` agent is installed. Use it only when the local runtime exposes that subagent and the user explicitly asks you to delegate planning.

If the `planner` subagent is unavailable or fails, tell the user explicitly (name the failure and say the plan is continuing inline) and continue planning inline.
