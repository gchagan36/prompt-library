# block-ai-attribution (OpenCode plugin)

OpenCode port of [`hooks/block-ai-attribution`](../../hooks/block-ai-attribution): denies shell commands that write AI attribution into a commit, tag, PR, issue, comment or release, and tells the model to retry without it.

```bash
../../install.sh --tool opencode --hooks            # global: ~/.config/opencode/plugins/
../../install.sh --tool opencode --hooks --project-dir ~/dev/app
```

OpenCode discovers plugin directories under `~/.config/opencode/plugins/` (or `<project>/.opencode/plugins/`) automatically, so nothing is written to `opencode.json(c)`. OpenCode reloads plugins when the files change.

## How it works

Claude Code has a `PreToolUse` event; OpenCode does not. The plugin registers a permission `evaluate` hook on the `shell` action, which OpenCode calls for every shell command after the configured permission rules are evaluated. When a command matches, the hook sets `effect = "deny"` with a message, which is what the model sees as the reason the call was blocked.

| | Claude Code hook | OpenCode plugin |
|---|---|---|
| Shell commands (`git commit/tag/notes/merge`, `gh pr/issue/release/api`) | scanned | scanned, as scanner-produced command strings |
| Message files (`-F`/`--file`/`--body-file`, `-F key=@file`) | scanned, relative paths resolved against `cwd` | scanned, relative paths resolved against the session's directory |
| GitHub MCP tools (`mcp__github__*`) | message fields scanned | **not scanned**: MCP tool input is not exposed to permission evaluation |
| Fails open | yes (bad JSON, missing `jq`) | yes (any scan error allows the command) |

Patterns are shared with the shell hook: `attribution.ts` mirrors `block-ai-attribution.sh`; keep the two in step.

## Env vars

Read once, when the OpenCode server loads the plugin, from the server's environment:

| Variable | Effect |
|---|---|
| `OPENCODE_ATTRIBUTION_PATTERN` | RegExp (case-insensitive) replacing the default pattern |
| `OPENCODE_ALLOW_AI_ATTRIBUTION=1` | Disable the plugin |

The Claude Code names (`CLAUDE_ATTRIBUTION_PATTERN`, `CLAUDE_ALLOW_AI_ATTRIBUTION`) are honoured when the OpenCode ones are unset, so one environment configures both.

## Tests

```bash
node --test plugins/block-ai-attribution/attribution.test.ts   # or: npm test
```

`attribution.ts` has no OpenCode imports so Node can run it directly (Node 22.6+ strips types; pass `--experimental-strip-types` before 22.18).
