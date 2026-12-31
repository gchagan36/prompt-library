# Prompt & Skill Library

A model-agnostic library of prompts, agent definitions, and workflow templates. Everything here is designed to survive model/pricing changes — plain markdown, no vendor lock-in.

## Structure

```
prompts/
  coding/     implementation, refactoring, debugging prompts
  review/     code review, security review checklists
  writing/    docs, PR descriptions, explanations
  analysis/   architecture, research, decision-making
skills/       skill definitions (portable SKILL.md format, shared by Claude Code and OpenCode)
agents/       subagent definitions (frontmatter + system prompt; translated for OpenCode on install)
commands/     slash commands (portable markdown with description frontmatter, shared by both tools)
hooks/        Claude Code hooks (one folder per hook, with a hook.json manifest)
plugins/      OpenCode plugins (ports of hooks; "opencode-plugin" in hook.json names them)
scripts/lib/  helpers sourced by install.sh
templates/    reusable document skeletons (ADRs, runbooks, PR bodies)
```

## Install

`./install.sh` links agents, commands, skills and hooks into `~/.claude` (or a single project); `--tool opencode` installs them into `~/.config/opencode` instead. Install everything, one category, or named items, and re-running is safe:

```bash
./install.sh --all                                # everything, for Claude Code
./install.sh --all --tool opencode                # everything, for OpenCode
./install.sh --skills --hooks                     # categories
./install.sh --agents planner,debugger            # specific items
./install.sh --commands review-pr --tool opencode # one command, for OpenCode
./install.sh                                      # interactive menu
```

Bundled commands: `plan` (turn requirements or a PRD into an implementation plan, waiting for confirmation before coding) and `review-pr` (multi-agent PR review). Both are plain markdown with `description` frontmatter and work in Claude Code and OpenCode unchanged. OpenCode installs can bind individual commands to a model in `~/.config/opencode/prompt-library.json` without adding a model to this repo.

See [INSTALL.md](INSTALL.md) for every option, project installs, uninstalling, adding a hook, and how agents are translated for OpenCode.

## Conventions

- One prompt per file. Filename = what it does (`refactor-to-small-files.md`).
- Each prompt file starts with a short frontmatter block:

```yaml
---
purpose: one-line description
model-notes: anything model-specific (usually empty)
last-validated: YYYY-MM-DD
---
```

- Write prompts to be **self-contained**: include the role, the constraints, the output format. A good prompt works pasted into any LLM chat, not just Claude Code.
- When a prompt produces a noticeably better result after tweaking, update the file — this library only compounds if it's maintained.

## Relationship to other config

- `~/.claude/CLAUDE.md` + `~/.claude/rules/` — *always-on* behavior for Claude Code sessions.
- `~/.config/opencode/opencode.json(c)` and `AGENTS.md` — the OpenCode equivalents.
- This library — *on-demand* prompts and definitions you invoke deliberately or copy elsewhere.
- Exocortex vault (`Knowledge/`) — durable *knowledge*; this repo is durable *tooling*. Link between them.
