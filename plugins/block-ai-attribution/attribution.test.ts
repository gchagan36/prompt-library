// Tests for attribution.ts, the detection logic of the block-ai-attribution
// plugin. Mirrors hooks/block-ai-attribution/test-block-ai-attribution.sh.
//
// Usage: node --test plugins/block-ai-attribution/attribution.test.ts
import { mkdtempSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import assert from "node:assert/strict"
import { test } from "node:test"
import { commandText, findAttribution, needsCwd, optionsFromEnv } from "./attribution.ts"

const TRAILER = "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
const FOOTER = "🤖 Generated with [Claude Code](https://claude.com/claude-code)"
const dir = mkdtempSync(join(tmpdir(), "block-ai-attribution-"))

function denies(command: string, cwd?: string): boolean {
  return findAttribution(commandText(command, cwd) ?? "") !== undefined
}

function allow(command: string, label: string, cwd?: string): void {
  assert.equal(findAttribution(commandText(command, cwd) ?? ""), undefined, label)
}

test("deny: git", () => {
  assert.ok(denies(`git commit -m "feat: x\n\n${TRAILER}"`), "commit -m trailer")
  assert.ok(denies(`git commit -m "$(cat <<'EOF'\nfeat: x\n\n${TRAILER}\nEOF\n)"`), "heredoc")
  assert.ok(denies('git commit -m "x" -m "co-authored-by: CLAUDE <a@b.c>"'), "mixed case")
  assert.ok(denies('git commit -m "x\n\nCo-Authored-By: Codex <codex@openai.com>"'), "codex")
  assert.ok(denies(`git tag -a v1 -m "${TRAILER}"`), "tag")
  assert.ok(denies(`gh pr create --title t --body "body\n\n${FOOTER}"`), "gh pr")
  assert.ok(denies(`gh issue comment 3 --body '${FOOTER}'`), "gh issue")
})

test("deny: message files", () => {
  writeFileSync(join(dir, "msg.txt"), `feat: x\n\n${TRAILER}\n`)
  writeFileSync(join(dir, "body.md"), `body\n${FOOTER}\n`)
  assert.ok(denies(`git commit -F ${dir}/msg.txt`), "absolute -F")
  assert.ok(denies("git commit -F msg.txt", dir), "relative -F resolved against cwd")
  assert.ok(denies("git commit -F msg.txt | cat", dir), "git after a pipe still scanned")
  assert.ok(denies(`gh pr create --title t --body-file ${dir}/body.md`), "--body-file")
  assert.ok(denies(`gh api repos/o/r/issues/1/comments -F body=@${dir}/body.md`), "-F key=@file")
})

test("allow", () => {
  allow('git commit -m "feat: add thing"', "plain commit")
  allow('git commit -m "x\n\nCo-Authored-By: Jane Doe <jane@example.com>"', "human co-author")
  allow('grep -r "Co-Authored-By: Claude" .', "grep for the trailer")
  allow(`echo '${FOOTER}'`, "non-write command with footer")
  allow('gh pr create --title t --body "what, why, how to test"', "clean PR")
  writeFileSync(join(dir, "clean.txt"), "feat: ok\n")
  allow(`git commit -F ${dir}/clean.txt`, "-F file without attribution")
  allow("git commit -F nope.txt", "-F missing file", dir)
})

test("cwd is only needed for relative message files", () => {
  assert.ok(needsCwd("git commit -F msg.txt"))
  assert.ok(!needsCwd(`git commit -F ${dir}/msg.txt`))
  assert.ok(!needsCwd('git commit -m "x"'))
})

test("options from env", () => {
  assert.ok(optionsFromEnv({}).enabled)
  assert.ok(!optionsFromEnv({ OPENCODE_ALLOW_AI_ATTRIBUTION: "1" }).enabled)
  assert.ok(!optionsFromEnv({ CLAUDE_ALLOW_AI_ATTRIBUTION: "1" }).enabled)
  assert.ok(findAttribution("wip: secret-marker", optionsFromEnv({ OPENCODE_ATTRIBUTION_PATTERN: "secret-marker" }).pattern))
  assert.ok(!findAttribution(TRAILER, optionsFromEnv({ CLAUDE_ATTRIBUTION_PATTERN: "secret-marker" }).pattern))
  assert.equal(optionsFromEnv({ OPENCODE_ATTRIBUTION_PATTERN: "(" }).pattern, optionsFromEnv({}).pattern, "bad pattern falls back")
})
