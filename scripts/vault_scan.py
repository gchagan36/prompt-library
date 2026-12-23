#!/usr/bin/env python3
"""Read-only health scanner for the Exocortex Obsidian vault.

Reports deterministic findings; never modifies the vault.

Usage:
    python3 scripts/vault_scan.py [--vault PATH] [--json] [--manifest PATH]

Exit codes: 0 = scan completed (findings or not), 2 = usage/vault error.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

DEFAULT_VAULT = "/mnt/c/Users/gchag/Development/exocortex"

# Top-level files that are instructions/templates, not ordinary notes.
INSTRUCTION_FILES = {"CLAUDE.md", "README.md", "DEFAULT_CLAUDE.md", "Knowledge/README.md"}
SKIP_DIRS = {".git", ".trash", ".obsidian"}
ALLOWED_ROOT_DOTFILES = {".gitignore"}
CONFLICT_PATTERNS = [
    re.compile(r"conflict", re.I),
    re.compile(r"\bcopy\b", re.I),
    re.compile(r"untitled", re.I),
    re.compile(r"\.(bak|tmp|swp)$", re.I),
    re.compile(r"~$"),
]
FRONTMATTER_REQUIRED = ("date", "tags", "source")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FENCE_RE = re.compile(r"^(```|~~~)")
LINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")


def parse_args(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--vault", default=os.environ.get("EXOCORTEX_VAULT", DEFAULT_VAULT))
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text summary")
    ap.add_argument("--manifest", metavar="PATH", help="write SHA-256 manifest JSON to PATH")
    return ap.parse_args(argv)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def split_frontmatter(text: str) -> tuple[dict | None, str | None, str, str | None]:
    """Return (frontmatter_dict_or_None, raw_frontmatter_or_None, body, parse_error).

    Minimal YAML via PyYAML when available; falls back to key presence parsing.
    parse_error is set when YAML parsing failed (e.g. unquoted `related: [[a]], [[b]]`).
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, None, text, None
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return None, None, text, None
    raw = "\n".join(lines[1:end])
    body = "\n".join(lines[end + 1 :])
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(raw)
        if not isinstance(data, dict):
            return None, raw, body, "frontmatter_not_mapping"
        return data, raw, body, None
    except Exception as exc:
        data = {}
        for line in lines[1:end]:
            m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
            if m:
                data[m.group(1)] = m.group(2).strip()
        first_line = str(exc).splitlines()[0] if str(exc) else "yaml parse error"
        return data, raw, body, f"invalid_yaml:{first_line}"


def strip_code(text: str) -> str:
    """Blank out fenced code blocks and inline code so examples aren't parsed as links."""
    out = []
    in_fence = False
    for line in text.splitlines():
        if FENCE_RE.match(line.strip()):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        out.append(INLINE_CODE_RE.sub("", line))
    return "\n".join(out)


def collect_notes(vault: Path) -> list[Path]:
    notes = []
    for root, dirs, files in os.walk(vault):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name.endswith(".md"):
                notes.append(Path(root) / name)
    return sorted(notes)


def collect_artifacts(vault: Path) -> list[dict]:
    """Stale or non-note artifacts that are cleanup candidates (read-only report)."""
    artifacts = []

    def add(path: Path, kind: str, detail: str = ""):
        rel = path.relative_to(vault).as_posix()
        size = path.stat().st_size if path.is_file() else dir_size(path)
        artifacts.append({"path": rel, "kind": kind, "size_bytes": size, "detail": detail})

    def dir_size(p: Path) -> int:
        total = 0
        for r, _d, fs in os.walk(p):
            for f in fs:
                try:
                    total += (Path(r) / f).stat().st_size
                except OSError:
                    pass
        return total

    for name in (".git", ".trash"):
        p = vault / name
        if p.exists():
            add(p, name.lstrip("."), "directory retained on disk; never auto-delete")

    for root, dirs, files in os.walk(vault):
        dirs[:] = [d for d in dirs if d not in {".git", ".trash", ".obsidian"}]
        rootp = Path(root)
        for d in dirs:
            if not any((rootp / d).iterdir()):
                add(rootp / d, "empty_dir")
        for f in files:
            fp = rootp / f
            rel = fp.relative_to(vault).as_posix()
            if f == ".gitkeep":
                add(fp, "git_placeholder")
            elif f.startswith(".") and "/" not in rel and f not in ALLOWED_ROOT_DOTFILES | SKIP_DIRS:
                add(fp, "stray_dotfile")
            elif f.startswith(".") and "/" in rel:
                # e.g. Daily/.gitkeeep — likely a typo'd placeholder
                add(fp, "stray_dotfile")
            elif any(p.search(f) for p in CONFLICT_PATTERNS) and fp.suffix == ".md":
                add(fp, "conflict_or_temp_copy")
    return artifacts


def build_index(notes: list[Path], vault: Path) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Map lookup keys -> note paths. Keys: full posix path without .md, basename."""
    by_path: dict[str, list[str]] = defaultdict(list)
    by_base: dict[str, list[str]] = defaultdict(list)
    for n in notes:
        rel = n.relative_to(vault).as_posix()
        stem = rel[:-3]
        by_path[stem.lower()].append(rel)
        by_base[n.stem.lower()].append(rel)
    return by_path, by_base


def resolve(target: str, by_path: dict, by_base: dict) -> tuple[list[str], str]:
    """Return (matches, how) for a wikilink target (alias/heading already stripped)."""
    t = target.strip().replace("\\", "/")
    if t.endswith(".md"):
        t = t[:-3]
    low = t.lower()
    if low in by_path:
        return by_path[low], "path"
    # collapse internal whitespace (recovers corrupted links like 'ope   rations')
    collapsed = re.sub(r"\s+", " ", low).strip()
    if collapsed in by_path:
        return by_path[collapsed], "path"
    base = os.path.basename(low)
    if base in by_base:
        return by_base[base], "basename"
    # last resort: case/whitespace-insensitive basename match
    norm = collapsed.replace(" ", "-")
    if norm in by_base:
        return by_base[norm], "basename-normalized"
    return [], "unresolved"


def link_suggestion(target: str, by_path: dict, by_base: dict) -> str | None:
    """Suggest a single high-confidence replacement target when resolution failed."""
    raw = target.strip()
    # 1. Internal-whitespace corruption: 'Projects/atelier/ope   rations'
    if re.search(r"\S\s{2,}\S", raw):
        squashed = re.sub(r"\s+", "", raw).lower()
        if squashed in by_path:
            return by_path[squashed][0][:-3]
    t = re.sub(r"\s+", " ", raw).lower()
    tokens = [tok.strip("()") for tok in re.split(r"[\s—–]+", t) if tok.strip("()")]
    # 2. '<project> — index' style links -> Projects/<project>/index
    if "index" in tokens and len(tokens) == 2:
        folder = tokens[0]
        if f"projects/{folder}/index" in by_path:
            return by_path[f"projects/{folder}/index"][0][:-3]
    # 2b. Bare project name (e.g. 'Scout') -> Projects/<project>/index
    if len(tokens) == 1 and f"projects/{tokens[0]}/index" in by_path:
        return by_path[f"projects/{tokens[0]}/index"][0][:-3]
    # 3. '<project> — <basename phrase>' where all words match one basename
    for key, paths in by_base.items():
        if len(paths) != 1 or key in {"index", "readme"}:
            continue
        if all(tok in key for tok in tokens):
            return paths[0][:-3]
    # 4. Exactly one basename token match
    candidates: set[str] = set()
    for tok in tokens:
        if tok in by_base:
            candidates.update(by_base[tok])
    if len(candidates) == 1:
        return next(iter(candidates))[:-3]
    return None


def check_frontmatter(rel: str, fm: dict | None, parse_error: str | None) -> list[dict]:
    issues = []
    if rel in INSTRUCTION_FILES or rel.endswith("_template.md"):
        return issues
    if fm is None:
        issues.append({"path": rel, "issue": "missing_frontmatter"})
        return issues
    if parse_error:
        issues.append({"path": rel, "issue": parse_error})
    for key in FRONTMATTER_REQUIRED:
        if key not in fm or fm[key] in (None, "", []):
            issues.append({"path": rel, "issue": f"missing_{key}"})
    d = fm.get("date")
    if d is not None:
        ds = str(d)
        if not DATE_RE.match(ds):
            issues.append({"path": rel, "issue": f"invalid_date:{ds}"})
    tags = fm.get("tags")
    if parse_error is None and tags is not None and not isinstance(tags, (list, tuple)):
        issues.append({"path": rel, "issue": "tags_not_list"})
    return issues


def scan(vault: Path) -> dict:
    notes = collect_notes(vault)
    by_path, by_base = build_index(notes, vault)
    now = dt.datetime.now(dt.timezone.utc)

    fm_issues: list[dict] = []
    broken: list[dict] = []
    ambiguous: list[dict] = []
    inbound: Counter[str] = Counter()
    outbound: Counter[str] = Counter()
    note_meta: dict[str, dict] = {}

    for path in notes:
        rel = path.relative_to(vault).as_posix()
        text = read_text(path)
        fm, raw, body, parse_error = split_frontmatter(text)
        fm_issues.extend(check_frontmatter(rel, fm, parse_error))

        created = None
        if fm and isinstance(fm.get("date"), (dt.date, dt.datetime)):
            created = fm["date"]
        elif fm and isinstance(fm.get("date"), str) and DATE_RE.match(fm["date"]):
            try:
                created = dt.date.fromisoformat(fm["date"])
            except ValueError:
                pass
        age_days = None
        if isinstance(created, dt.datetime):
            created = created.date()
        if isinstance(created, dt.date):
            age_days = (dt.date.today() - created).days
        elif rel.startswith("Conversations/"):
            m = re.match(r"(\d{4}-\d{2}-\d{2})", path.name)
            if m:
                try:
                    age_days = (dt.date.today() - dt.date.fromisoformat(m.group(1))).days
                except ValueError:
                    pass
        note_meta[rel] = {"age_days": age_days, "frontmatter": fm is not None}

        if rel in INSTRUCTION_FILES or rel.endswith("_template.md"):
            continue
        clean = strip_code(body)
        for lineno, line in enumerate(clean.splitlines(), 1):
            for m in LINK_RE.finditer(line):
                inner = m.group(1)
                target = inner.split("|", 1)[0].split("#", 1)[0].strip()
                if not target or "<" in target or ">" in target:
                    continue  # same-page heading link or template placeholder
                matches, how = resolve(target, by_path, by_base)
                if not matches:
                    broken.append(
                        {
                            "path": rel,
                            "line": lineno,
                            "target": target,
                            "suggestion": link_suggestion(target, by_path, by_base),
                        }
                    )
                    continue
                if len(matches) > 1 and how == "basename":
                    ambiguous.append({"path": rel, "line": lineno, "target": target, "matches": matches})
                for h in matches:
                    if h != rel:
                        inbound[h] += 1
                        outbound[rel] += 1
                # count links to self as outbound only
                if rel in matches:
                    outbound[rel] += 1

    orphans = []
    for rel, meta in note_meta.items():
        if rel.startswith("Projects/") and rel.endswith("index.md"):
            continue
        if rel.endswith("index.md") or rel in INSTRUCTION_FILES or rel.endswith("_template.md"):
            continue
        if inbound[rel] == 0 and outbound[rel] == 0:
            orphans.append(
                {
                    "path": rel,
                    "age_days": meta["age_days"],
                    "stale": meta["age_days"] is not None and meta["age_days"] > 30,
                }
            )

    # Project index drift
    projects_dir = vault / "Projects"
    index_file = projects_dir / "index.md"
    project_folders = sorted(
        p.name for p in projects_dir.iterdir() if p.is_dir() and not p.name.startswith(".")
    )
    index_text = read_text(index_file) if index_file.exists() else ""
    index_targets = set()
    for m in LINK_RE.finditer(strip_code(index_text)):
        target = m.group(1).split("|", 1)[0].split("#", 1)[0].strip()
        index_targets.add(target.strip("/"))
    index_drift = {
        "folders_missing_from_index": [
            f for f in project_folders if not any(t.startswith(f"Projects/{f}/") or t == f for t in index_targets)
        ],
        "index_links_without_folder": sorted(
            {
                t.split("/")[1]
                for t in index_targets
                if t.startswith("Projects/") and len(t.split("/")) > 2 and t.split("/")[1] not in project_folders
                and "<" not in t
            }
        ),
        "folders_missing_index_md": [
            f for f in project_folders if not (projects_dir / f / "index.md").exists()
        ],
    }

    dup_basenames = {k: v for k, v in by_base.items() if len(v) > 1 and k in {"index", "readme", "decisions"}}
    dup_content = find_duplicate_content(notes)

    result = {
        "vault": str(vault),
        "generated_at": now.isoformat(timespec="seconds"),
        "counts": {
            "notes": len(notes),
            "by_top_folder": dict(Counter(p.relative_to(vault).parts[0] for p in notes if len(p.relative_to(vault).parts) > 1)),
        },
        "frontmatter_issues": fm_issues,
        "broken_links": broken,
        "ambiguous_links": ambiguous,
        "orphans": orphans,
        "stale_artifacts": collect_artifacts(vault),
        "index_drift": index_drift,
        "duplicate_basenames": dup_basenames,
        "duplicate_content": dup_content,
    }
    return result


def find_duplicate_content(notes: list[Path]) -> list[list[str]]:
    """Group non-trivial notes with identical bodies (ignoring frontmatter/whitespace)."""
    groups: dict[str, list[str]] = defaultdict(list)
    for n in notes:
        text = read_text(n)
        _, _, body, _ = split_frontmatter(text)
        norm = re.sub(r"\s+", " ", body).strip()
        if len(norm) < 60:
            continue
        groups[norm].append(str(n))
    return [sorted(v) for v in groups.values() if len(v) > 1]


def write_manifest(vault: Path, manifest_path: Path) -> None:
    entries = []
    for p in sorted(vault.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(vault).as_posix()
        if rel.startswith(".git/") or rel.startswith(".obsidian/"):
            continue
        rel_parts = rel.split("/", 1)
        try:
            st = p.stat()
        except OSError:
            continue
        entries.append(
            {
                "path": rel,
                "size": st.st_size,
                "mtime": dt.datetime.fromtimestamp(st.st_mtime, dt.timezone.utc).isoformat(timespec="seconds"),
                "sha256": sha256(p),
            }
        )
    manifest = {"vault": str(vault), "created_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "files": entries}
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def summary(r: dict) -> str:
    lines = []
    c = r["counts"]
    lines.append(f"Vault: {r['vault']}  ({c['notes']} notes)")
    lines.append(f"  by folder: {c['by_top_folder']}")
    for key, label in [
        ("broken_links", "Broken links"),
        ("ambiguous_links", "Ambiguous links"),
        ("frontmatter_issues", "Frontmatter issues"),
        ("orphans", "Orphans (0 in / 0 out)"),
        ("stale_artifacts", "Stale artifacts"),
    ]:
        lines.append(f"{label}: {len(r[key])}")
    lines.append(f"  orphans older than 30d: {sum(1 for o in r['orphans'] if o['stale'])}")
    lines.append(f"  duplicate content groups: {len(r['duplicate_content'])}")
    drift = r["index_drift"]
    for k, v in drift.items():
        if v:
            lines.append(f"Index drift — {k}: {v}")
    lines.append("\nSuggestions for broken links:")
    for b in r["broken_links"]:
        if b["suggestion"]:
            lines.append(f"  {b['path']}:{b['line']}  {b['target']!r} -> {b['suggestion']!r}")
        else:
            lines.append(f"  {b['path']}:{b['line']}  {b['target']!r} (unresolved, no unique suggestion)")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    vault = Path(args.vault)
    if not vault.is_dir():
        print(f"vault not found: {vault}", file=sys.stderr)
        return 2
    if args.manifest:
        write_manifest(vault, Path(args.manifest))
    result = scan(vault)
    if args.json:
        print(json.dumps(result, indent=2, default=str))
    else:
        print(summary(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
