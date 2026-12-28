// OpenCode plugin: deny shell commands that write AI attribution into commits,
// tags, PRs, issues, comments or releases ("Co-Authored-By: Claude …" trailers,
// "Generated with Claude Code" footers, ...). The deny reason tells the model to
// retry without the attribution.
//
// Port of hooks/block-ai-attribution/block-ai-attribution.sh. OpenCode has no
// PreToolUse event, so this runs as a permission `evaluate` hook on the `shell`
// action: OpenCode calls it for every shell command after the configured rules
// are evaluated, and setting `effect = "deny"` blocks the call with `message` as
// the reason the model sees. GitHub MCP tool inputs are not exposed to
// permission evaluation, so those calls are not scanned (see README.md).
//
// Fails open: a scan error never blocks a command.
//
// Env, read when the plugin loads (the OpenCode server's environment):
//   OPENCODE_ATTRIBUTION_PATTERN   RegExp (case-insensitive) replacing the default
//   OPENCODE_ALLOW_AI_ATTRIBUTION  1 disables the plugin
// The CLAUDE_* equivalents are honoured when the OpenCode ones are unset.
import { Plugin } from "@opencode/plugin"
import type { PermissionEvaluation } from "@opencode/plugin/promise/permission"
import { WRITE_CMD, commandText, findAttribution, needsCwd, optionsFromEnv } from "./attribution.ts"

export { DEFAULT_PATTERN, WRITE_CMD } from "./attribution.ts"

export default Plugin.define({
  id: "block-ai-attribution",
  async setup(ctx) {
    const { enabled, pattern } = optionsFromEnv(process.env)
    if (!enabled) return

    const directory = async (sessionID: string) => {
      try {
        const session = await ctx.session.get({ sessionID })
        return session.location.directory
      } catch {
        return ctx.location.directory
      }
    }

    const deny = (event: PermissionEvaluation, matched: string) => {
      event.effect = "deny"
      event.message =
        `AI attribution is not allowed in commits/PRs (matched: ${matched}). Remove it and retry.`
    }

    const check = async (event: PermissionEvaluation) => {
      if (event.action !== "shell") return
      let cwd: string | undefined
      for (const command of event.resources) {
        if (!WRITE_CMD.test(command)) continue
        if (cwd === undefined && needsCwd(command)) cwd = await directory(event.sessionID)
        const matched = findAttribution(commandText(command, cwd) ?? "", pattern)
        if (matched) return deny(event, matched)
      }
    }

    const registration = await ctx.permission.hook("evaluate", async (event) => {
      try {
        await check(event)
      } catch (error) {
        console.error("[block-ai-attribution] scan failed; allowing", error)
      }
    })
    return () => void registration.dispose()
  },
})
