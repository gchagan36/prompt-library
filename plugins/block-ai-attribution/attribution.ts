// Detection logic for the block-ai-attribution plugin. No OpenCode imports, so
// it can be unit-tested with `node --test attribution.test.ts`.
//
// A port of hooks/block-ai-attribution/block-ai-attribution.sh. The patterns and
// the rules are the same; keep the two in step.
import { readFileSync } from "node:fs"
import { resolve } from "node:path"

export const AI_NAMES =
  "claude|anthropic|codex|openai|chatgpt|gpt|copilot|gemini|cursor|aider"

export const DEFAULT_PATTERN = new RegExp(
  `co-authored-by:.*(${AI_NAMES})` +
    `|noreply@(anthropic|openai)\\.com` +
    `|generated (with|by).*(${AI_NAMES})` +
    `|🤖 *generated` +
    `|claude\\.com/claude-code` +
    `|claude\\.ai/code`,
  "i",
)

// Shell commands that write a message somewhere public.
export const WRITE_CMD = /\bgit\b[^|;&]*\b(commit|tag|notes|merge)\b|\bgh\s+(pr|issue|release|api)\b/

// Message files named on a command line: -F/--file/--body-file <path>, or -F key=@path.
const FILE_FLAG = /(-F|--file|--body-file)(=|\s+)(\S+)/g

const MAX_MATCH = 120

export interface Options {
  enabled: boolean
  pattern: RegExp
}

// Reads the plugin's settings from a process environment (the OpenCode server's).
// The CLAUDE_* names are honoured too, so one environment configures both ports.
export function optionsFromEnv(env: Record<string, string | undefined>): Options {
  const enabled =
    env.OPENCODE_ALLOW_AI_ATTRIBUTION !== "1" && env.CLAUDE_ALLOW_AI_ATTRIBUTION !== "1"
  const custom = env.OPENCODE_ATTRIBUTION_PATTERN ?? env.CLAUDE_ATTRIBUTION_PATTERN
  if (!custom) return { enabled, pattern: DEFAULT_PATTERN }
  try {
    return { enabled, pattern: new RegExp(custom, "i") }
  } catch {
    return { enabled, pattern: DEFAULT_PATTERN }
  }
}

// The first attribution match in `text`, shortened for the deny message, or undefined.
export function findAttribution(text: string, pattern: RegExp = DEFAULT_PATTERN): string | undefined {
  const match = text.match(pattern)
  return match ? match[0].slice(0, MAX_MATCH) : undefined
}

// Message files named by `command`, resolved against `cwd` when relative.
export function referencedFiles(command: string, cwd?: string): string[] {
  const files: string[] = []
  for (const match of command.matchAll(FILE_FLAG)) {
    let path = match[3]
    if (path.startsWith("@")) path = path.slice(1)
    if (path.includes("=@")) path = path.slice(path.indexOf("=@") + 2)
    path = path.replace(/["']/g, "")
    if (!path || path === "-") continue
    files.push(cwd && !isAbsolute(path) ? resolve(cwd, path) : path)
  }
  return files
}

function isAbsolute(path: string): boolean {
  return path.startsWith("/")
}

// True when `command` names a message file with a relative path, so the caller
// knows it needs the session directory before it can read the file.
export function needsCwd(command: string): boolean {
  return referencedFiles(command).some((path) => !isAbsolute(path))
}

// The text to scan for a command: the command itself plus any message file it
// names. Undefined when the command does not write a message.
export function commandText(command: string, cwd?: string): string | undefined {
  if (!WRITE_CMD.test(command)) return undefined
  const parts = [command]
  for (const file of referencedFiles(command, cwd)) {
    try {
      parts.push(readFileSync(file, "utf8"))
    } catch {
      // A missing or unreadable file is not scanned, as in the shell hook.
    }
  }
  return parts.join("\n")
}
