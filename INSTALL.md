# Installing

`install.sh` links this library's agents, commands, skills and hooks into Claude Code, or their OpenCode equivalents into OpenCode (`--tool opencode`). Install everything, one category, or only the items you name. Run it again any time: items already in place are left alone.

## Requirements

- bash 4.4 or newer (macOS ships 3.2: `brew install bash`, then run `bash install.sh`)
- `jq`, only for installing or removing hooks (it reads `hook.json`, and edits `settings.json` for Claude Code)
- Claude Code, or OpenCode 2 for `--tool opencode`

## Quick start

```bash
git clone git@github.com:gchagan36/prompt-library.git ~/development/prompt-library
cd ~/development/prompt-library
./install.sh --all                 # Claude Code
./install.sh --all --tool opencode # OpenCode
```

Restart Claude Code or open a new session so it picks up the changes. OpenCode reloads config, agents, skills and plugins on save, so nothing to restart there.

## What gets installed where

### Claude Code (default)

| Kind | Source in this repo | Installed to (global) |
|---|---|---|
| Agent | `agents/<name>.md` | `~/.claude/agents/<name>.md` |
| Command | `commands/<name>.md` | `~/.claude/commands/<name>.md` |
| Skill | `skills/<name>/` (folder with `SKILL.md`) | `~/.claude/skills/<name>/` |
| Hook | `hooks/<name>/` (folder with `hook.json`) | script linked to `~/.claude/hooks/`, and registered in `~/.claude/settings.json` |

### OpenCode (`--tool opencode`)

| Kind | Source in this repo | Installed to (global) |
|---|---|---|
| Agent | `agents/<name>.md`, translated (see below) | `~/.config/opencode/agents/<name>.md` |
| Command | `commands/<name>.md` (same format, or generated copy with a local model map) | `~/.config/opencode/commands/<name>.md` |
| Skill | `skills/<name>/` (same `SKILL.md` format) | `~/.config/opencode/skills/<name>/` |
| Hook | `plugins/<plugin>/` (folder with `index.ts`) | `~/.config/opencode/plugins/<plugin>/`, discovered automatically |

Commands are format-compatible and linked as-is for both tools. `plan` turns requirements or a `.prd.md` file into an implementation plan; in PRD mode it writes plan files to `.plans/` in the project. `review-pr` delegates to the `code-reviewer`, `comment-analyzer`, `pr-test-analyzer`, `silent-failure-hunter`, `type-design-analyzer` and `code-simplifier` agents; install those for the full multi-agent pass (a missing agent's lens is run inline).

**OpenCode command model map (optional).** Commands in this repo stay model-agnostic. To make specific commands always run on a chosen model without switching your session model, create `prompt-library.json` in the OpenCode target directory (`~/.config/opencode/prompt-library.json` for global installs, `<project>/.opencode/prompt-library.json` for project installs):

```json
{
  "commandModels": {
    "plan": "openrouter/z-ai/glm-5.4",
    "review-pr": "openrouter/z-ai/glm-5.4"
  }
}
```

Model references use OpenCode's `provider/model` form (an optional `#variant` suffix is allowed). For each mapped command, the OpenCode installer writes a generated copy with `model:` in its frontmatter; unmapped commands stay symlinks. Re-run the installer after editing the map or the command source. `/review-pr`'s subagents inherit the command's model because generated OpenCode agents omit `model:`. Config values must be non-empty strings with no whitespace and a `/` separating provider and model; unknown command names stop the install. `jq` is required to read the map.

OpenCode hooks are plugins, not scripts: Claude Code's hook events have no OpenCode equivalent. A hook is portable when its `hook.json` names a plugin with `"opencode-plugin": "<folder under plugins/>"`; the installer links that folder. Hooks without one (`worktree-create`, whose job OpenCode's built-in worktree tool already does) are reported as *not available for OpenCode* and skipped.

**Agents are translated, not linked.** Claude Code agent frontmatter (`tools:`, `model: opus`, `name:`) isn't the OpenCode shape, so for OpenCode the installer writes a generated copy next to the original body:

- `mode: subagent` (Claude Code `agents/` are subagents).
- `tools:` becomes a `permissions` list that denies everything and allows the matching OpenCode actions (`Read` → `read`, `Grep` → `grep`, `Bash` → `shell`, `Edit`/`Write` → `edit`, `Task` → `subagent`, ...). An agent with no `tools:` inherits the defaults.
- `model:` is dropped, so the subagent inherits the session's model.
- The Markdown body is copied unchanged.

The generated file carries a comment naming its source. Re-running the installer updates it when the source changes (the old copy is kept as `<name>.md.bak.<timestamp>`); a file without that comment is treated as yours and left alone. Mapped OpenCode commands use the same generated-file convention and marker. Edit `agents/<name>.md` or `commands/<name>.md`, never the generated copy.

OpenCode also reads `~/.claude/skills` directly, so a Claude Code skills install is already visible there; `--tool opencode` installs into OpenCode's own directory instead.

`prompts/` and `templates/` are reference material, not config, so the installer ignores them.

## Choosing what to install

| Command | Installs |
|---|---|
| `./install.sh --all` | every agent, command, skill and hook |
| `./install.sh --agents` | all agents |
| `./install.sh --commands` | all commands |
| `./install.sh --skills` | all skills |
| `./install.sh --hooks` | all hooks |
| `./install.sh --skills --hooks` | skills and hooks, no agents |
| `./install.sh --agents planner,debugger` | only those two agents |
| `./install.sh --commands review-pr --tool opencode` | one command, for OpenCode |
| `./install.sh --skills vault-distill --hooks worktree-create` | one skill and one hook |
| `./install.sh --all --tool opencode` | every agent, command, skill and hook, for OpenCode |
| `./install.sh --tool opencode --agents planner --hooks block-ai-attribution` | one translated agent and the plugin, for OpenCode |
| `./install.sh` (in a terminal) | interactive menu: everything, a category, or pick items by number |

Names are the file or folder names without extensions. Run `./install.sh --list` to see them (`--list --tool opencode` for OpenCode). An unknown name stops the run before anything changes.

## Where to install

By default, items go into the tool's global directory (`~/.claude`, or `~/.config/opencode` with `--tool opencode`) and apply to every project.

To install for one project only, pass the project directory. Items go into `<project>/.claude/` (or `<project>/.opencode/`):

```bash
./install.sh --hooks --project-dir ~/development/my-app
```

`--project-dir` implies `--target project`. Use `--target global` to name the default explicitly.

## Checking what's installed

```bash
./install.sh --list                                  # global target
./install.sh --list --project-dir ~/dev/app          # a project
./install.sh --list --tool opencode                  # OpenCode
```

Each item shows one of:

- `installed`: links to this repo and is current (for an OpenCode agent: the generated copy matches the source)
- `installed, out of date`: a generated OpenCode agent whose source changed; re-run the installer to update it
- `not available for OpenCode`: a hook with no plugin port
- `not installed`
- `exists, not from this repo`: a file or folder is already there, and the installer won't replace it without `--force`

For hooks, the line also shows whether the hook is registered in `settings.json` (Claude Code only).

## Previewing

`--dry-run` prints every change it would make and changes nothing. Add it to any command:

```bash
./install.sh --all --dry-run
```

## Updating

Items are symlinks, so updating is a `git pull`. Run `./install.sh` again only if you've added a new agent, command, skill or hook, or (for OpenCode) after editing an agent, since those are generated copies. Re-running is safe.

## Removing

`--uninstall` takes the same selectors and removes only what this repo installed (pass `--tool opencode` to remove an OpenCode install):

```bash
./install.sh --uninstall --all                               # remove everything from Claude Code
./install.sh --uninstall --skills vault-distill
./install.sh --uninstall --hooks                              # removes the link and the settings.json entry
./install.sh --uninstall --all --tool opencode                # remove everything from OpenCode
```

Files that aren't from this repo are left alone, with a warning.

## Copy instead of symlink

```bash
./install.sh --all --copy
```

Copies are standalone. They won't pick up later edits to this repo, so re-run the install after you change anything. Use symlinks (the default) if you're editing the library.

## Existing files and settings

- **A file or folder with the same name that isn't from this repo** is skipped with a warning. Pass `--force` to replace it. The original is kept as `<name>.bak.<timestamp>`.
- **`settings.json`**: before the first change in a run, the installer backs it up to `settings.json.bak.<timestamp>`. It adds only the hook entry it needs and keeps every other key. Hook entries are matched by exact command, so re-running never adds duplicates. If `settings.json` isn't valid JSON, the installer stops and changes nothing.
- **Hook entries it writes** run the script through `$HOME/.claude/hooks/<script>` (global) or `$CLAUDE_PROJECT_DIR/.claude/hooks/<script>` (project). Nothing is hard-coded to your username or home path.

## All options

| Option | Effect |
|---|---|
| `--all` | every agent, command, skill and hook |
| `--agents [a,b]`, `--commands [a,b]`, `--skills [a,b]`, `--hooks [a,b]` | a category; with no names, the whole category |
| `--tool claude\|opencode` | install for Claude Code (default) or OpenCode |
| `--list` | show availability and install status |
| `--uninstall` | remove what this repo installed for the selection |
| `--target global\|project` | the tool's global directory (default) or `<dir>/.claude` (`.opencode` for OpenCode) |
| `--project-dir DIR` | project directory; implies `--target project` |
| `--copy` | copy instead of symlink |
| `--force` | replace files not from this repo (backed up first) |
| `--dry-run` | show what would change |
| `-h`, `--help` | show usage |

## Adding a new command

Create `commands/<name>.md` with a `description` in frontmatter and the prompt body below it. Keep frontmatter to `description` only and write arguments with `$ARGUMENTS` (or `$1`, `$2`) where they belong, so Claude Code and OpenCode expand them the same way:

```markdown
---
description: Review a pull request
---

Review $ARGUMENTS for bugs and missing tests.
```

`./install.sh --list` shows it, and `./install.sh --commands <name>` installs it.

## Adding a new hook

Create `hooks/<name>/` with two files:

- `hook.json`: which event the hook runs on, and which script to link.

  ```json
  {
    "event": "PreToolUse",
    "matcher": "Bash",
    "script": "my-hook.sh"
  }
  ```

  `event` and `script` are required. `matcher` is optional; leave it out for events that take none.
- The script itself, named in `script`. Mark it executable (`chmod +x`) and commit it with that mode.

`./install.sh --list` will show it, and `./install.sh --hooks <name>` installs it.

To offer it for OpenCode too, write a plugin under `plugins/<id>/` (an `index.ts` that calls `Plugin.define`; see [plugins/block-ai-attribution](plugins/block-ai-attribution/README.md)) and add `"opencode-plugin": "<id>"` to `hook.json`. `./install.sh --tool opencode --hooks <name>` then links the plugin folder into OpenCode's plugins directory.

## Running the tests

```bash
./test-install.sh                                          # the installer
./hooks/block-ai-attribution/test-block-ai-attribution.sh  # the Claude Code hook
node --test plugins/block-ai-attribution/attribution.test.ts  # the OpenCode plugin's detection logic
```

The installer tests run against throwaway home and project directories, so your real `~/.claude` and `~/.config/opencode` are never touched.
