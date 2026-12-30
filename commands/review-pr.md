---
description: Comprehensive PR review using specialized agents (code-reviewer, comment-analyzer, pr-test-analyzer, silent-failure-hunter, type-design-analyzer, code-simplifier). Use for a multi-agent PR review pass.
---
<!-- provenance: ported from https://github.com/affaan-m/ECC/blob/a839c079396b872b2f2853dc0fe7c36dc4cb552c/commands/review-pr.md (2026-09-05) -->

Run a comprehensive multi-perspective review of a pull request.

## Usage

`/review-pr [PR-number-or-URL] [--focus=comments|tests|errors|types|code|simplify]`

Arguments: $ARGUMENTS

If no PR is specified, review the current branch's PR. If no focus is specified, run the full review stack.

## Steps

1. Identify the PR:
   - use `gh pr view` to get PR details, changed files, and diff
2. Find project guidance:
   - look for `CLAUDE.md`, `AGENTS.md`, lint config, TypeScript config, repo conventions
3. Run specialized review agents:
   - full stack: `code-reviewer`, `comment-analyzer`, `pr-test-analyzer`, `silent-failure-hunter`, `type-design-analyzer`, `code-simplifier`
   - with `--focus`, run only the matching agent:
     - `--focus=code` → `code-reviewer`
     - `--focus=comments` → `comment-analyzer`
     - `--focus=tests` → `pr-test-analyzer`
     - `--focus=errors` → `silent-failure-hunter`
     - `--focus=types` → `type-design-analyzer`
     - `--focus=simplify` → `code-simplifier`
   - if a named agent is not installed, perform that review lens inline instead
4. Aggregate results:
   - dedupe overlapping findings
   - rank by severity
5. Report findings grouped by severity

## Confidence Rule

Only report issues with confidence >= 80:

- Critical: bugs, security, data loss
- Important: missing tests, quality problems, style violations
- Advisory: suggestions only when explicitly requested
