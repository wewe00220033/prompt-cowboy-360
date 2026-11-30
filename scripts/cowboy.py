#!/usr/bin/env python3
"""Deterministic verifier, stats reporter, catalog search, and library CLI for prompt-cowboy-360."""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any

ALLOWED_ENUMS = {
    "asks": {"yes", "partial", "no", "unknown"},
    "memory": {"yes", "partial", "no", "unknown"},
    "library": {"yes", "partial", "no", "unknown"},
    "claude": {"mcp", "skill", "extension", "native", "none", "unknown"},
    "free": {"yes", "limited", "trial", "no", "unknown"},
    "oss": {"yes", "no", "unknown"},
}

PRICE_PATTERN = re.compile(
    r"\$\s*\d[\d,.]*"
    r"|€\s*\d|\d\s*€"
    r"|£\s*\d|\d\s*£"
    r"|\bUSD\s*\d|\b\d+\s*USD\b"
    r"|\bEUR\s*\d|\b\d+\s*EUR\b"
    r"|/pricing\b"
    r"|\b\d+[.,]\d{2}\b"
    r"|\b\d+\s*/\s*month\b"
)


def detect_layout(script_path: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    """Return (repo_or_skill_root, skill_dir) supporting both repo layout and standalone installed layout."""
    root = script_path.resolve().parent.parent
    repo_skill = root / "skills" / "prompt-cowboy"
    if (repo_skill / "SKILL.md").is_file():
        return root, repo_skill
    if (root / "SKILL.md").is_file():
        return root, root
    raise FileNotFoundError(f"Could not locate SKILL.md relative to {root}")


def load_json(path: pathlib.Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_catalog(skill_dir: pathlib.Path, settings: dict[str, Any]) -> pathlib.Path:
    candidates = settings.get("paths", {}).get("catalog_candidates", [])
    for rel in candidates:
        p = (skill_dir / rel).resolve()
        if p.is_file():
            return p
    raise FileNotFoundError(f"Could not resolve catalog.json from candidates: {candidates}")


def resolve_rel(skill_dir: pathlib.Path, rel: str) -> pathlib.Path:
    return (skill_dir / rel).resolve()


def parse_frontmatter(skill_md_path: pathlib.Path) -> str:
    text = skill_md_path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not m:
        raise ValueError("Missing YAML frontmatter in SKILL.md")
    return m.group(1)


def collect_price_scan_targets(root: pathlib.Path, skill_dir: pathlib.Path) -> list[pathlib.Path]:
    targets: list[pathlib.Path] = []
    if root != skill_dir:
        for name in ("README.md", "CONTRIBUTING.md"):
            p = root / name
            if p.is_file():
                targets.append(p)
        for rel in (
            "data/catalog.json",
            "data/sources/verification-report.md",
            "data/sources/bridge-round-summary.md",
        ):
            p = root / rel
            if p.is_file():
                targets.append(p)
        for folder in ("skills", "prompts", "platforms"):
            d = root / folder
            if d.is_dir():
                targets.extend([f for f in d.rglob("*") if f.is_file()])
    else:
        for f in root.rglob("*"):
            if f.is_file() and f.suffix.lower() in {".md", ".json", ".txt"}:
                targets.append(f)
    return sorted(set(targets))


def cmd_verify(root: pathlib.Path, skill_dir: pathlib.Path) -> int:
    errors: list[str] = []

    settings_path = skill_dir / "settings.json"
    try:
        settings = load_json(settings_path)
    except Exception as exc:
        print(f"[FAIL] settings.json invalid: {exc}")
        return 1

    paths_cfg = settings.get("paths", {})
    for key in ("profile", "library_index", "question_bank", "frameworks_router", "trick_matrix"):
        rel = paths_cfg.get(key)
        if not rel:
            errors.append(f"settings.json missing paths.{key}")
            continue
        resolved = resolve_rel(skill_dir, rel)
        if not resolved.is_file():
            errors.append(f"Missing file for paths.{key}: {resolved}")
        elif resolved.suffix == ".json":
            try:
                load_json(resolved)
            except Exception as exc:
                errors.append(f"Invalid JSON in {resolved}: {exc}")

    # Verify library templates exist
    lib_idx_path = resolve_rel(skill_dir, paths_cfg.get("library_index", "./library/index.json"))
    if lib_idx_path.is_file():
        try:
            lib_idx = load_json(lib_idx_path)
            for tpl in lib_idx.get("templates", []):
                tpl_file = (lib_idx_path.parent / tpl.get("file", "")).resolve()
                if not tpl_file.is_file():
                    errors.append(f"Missing library template for '{tpl.get('id')}': {tpl_file}")
        except Exception as exc:
            errors.append(f"Failed validating library templates: {exc}")

    # Verify catalog.json
    try:
        cat_path = resolve_catalog(skill_dir, settings)
        catalog = load_json(cat_path)
        tools = catalog.get("tools", [])
        if len(tools) < 135:
            errors.append(f"Expected >= 135 tools in catalog.json, found {len(tools)}")
        seen_ids: set[str] = set()
        for idx, tool in enumerate(tools):
            tid = tool.get("id")
            if not tid:
                errors.append(f"Tool at index {idx} missing id")
                continue
            if tid in seen_ids:
                errors.append(f"Duplicate tool id in catalog.json: {tid}")
            seen_ids.add(tid)
            for field, allowed in ALLOWED_ENUMS.items():
                val = tool.get(field)
                if val not in allowed:
                    errors.append(f"Tool '{tid}' has invalid {field}='{val}'")
        dead = catalog.get("dead_or_moved", [])
        if not isinstance(dead, list) or len(dead) == 0:
            errors.append("catalog.json missing non-empty dead_or_moved array")
    except Exception as exc:
        errors.append(f"catalog.json check failed: {exc}")

    # Verify SKILL.md frontmatter
    try:
        fm = parse_frontmatter(skill_dir / "SKILL.md")
        if not re.search(r"(?m)^name:\s*prompt-cowboy\s*$", fm):
            errors.append("SKILL.md frontmatter missing 'name: prompt-cowboy'")
        if not re.search(r"(?m)^license:\s*MIT\s*$", fm):
            errors.append("SKILL.md frontmatter missing 'license: MIT'")
        if "قفّل" in fm or "/lock360" in fm:
            errors.append("SKILL.md frontmatter collides with lock360 triggers")
    except Exception as exc:
        errors.append(f"SKILL.md check failed: {exc}")

    # Zero-Price Gate
    for target in collect_price_scan_targets(root, skill_dir):
        try:
            text = target.read_text(encoding="utf-8")
        except Exception as exc:
            errors.append(f"Could not read {target}: {exc}")
            continue
        hits = PRICE_PATTERN.findall(text)
        if hits:
            errors.append(f"Price pattern found in {target}: {', '.join(hits[:5])}")

    # Gist archive must stay untracked (price-free repo rule)
    gist_rel = "data/sources/prompt-cowboy--5.md"
    if (root / gist_rel).is_file():
        gi = root / ".gitignore"
        if not gi.is_file() or gist_rel not in gi.read_text(encoding="utf-8"):
            errors.append("Gist archive exists but is not listed in .gitignore")

    # Personal save targets must stay gitignored (privacy rule, repo layout only)
    gi_path = root / ".gitignore"
    if gi_path.is_file():
        gi_text = gi_path.read_text(encoding="utf-8")
        for key in ("save_profile", "save_templates"):
            rel = paths_cfg.get(key)
            if not rel:
                errors.append(f"settings.json missing paths.{key}")
                continue
            tail = rel[2:] if rel.startswith("./") else rel
            if tail not in gi_text and f"skills/prompt-cowboy/{tail}" not in gi_text:
                errors.append(f"paths.{key} ({rel}) is not listed in .gitignore")

    if errors:
        print("[FAIL] Verification failed:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(
        f"[OK] All checks passed! Tools={len(catalog['tools'])}, "
        f"Dead/Moved={len(catalog['dead_or_moved'])}, Zero-Price-Gate=CLEAN, "
        f"SkillRoot={skill_dir}"
    )
    return 0


def cmd_stats(skill_dir: pathlib.Path) -> int:
    settings = load_json(skill_dir / "settings.json")
    catalog = load_json(resolve_catalog(skill_dir, settings))
    tools = catalog.get("tools", [])
    total = len(tools)
    asks_yes = sum(1 for t in tools if t.get("asks") == "yes")
    oss_yes = sum(1 for t in tools if t.get("oss") == "yes")
    mem_yes = sum(1 for t in tools if t.get("memory") == "yes")
    lib_yes = sum(1 for t in tools if t.get("library") == "yes")
    claude_int = sum(1 for t in tools if t.get("claude") in {"mcp", "skill"})
    dead_cnt = len(catalog.get("dead_or_moved", []))

    print("Prompt Cowboy 360° — Catalog Stats")
    print(f"- Total tools/repos: {total}")
    print(f"- Clarifying-questions first (asks=yes): {asks_yes}")
    print(f"- Open-source (oss=yes): {oss_yes}")
    print(f"- Memory support (memory=yes): {mem_yes}")
    print(f"- Library support (library=yes): {lib_yes}")
    print(f"- Claude MCP / Skill integrations: {claude_int}")
    print(f"- Dead / migrated / archived tracked: {dead_cnt}")
    return 0


def cmd_search(skill_dir: pathlib.Path, query: str, asks: str | None, oss: str | None, claude: str | None) -> int:
    settings = load_json(skill_dir / "settings.json")
    catalog = load_json(resolve_catalog(skill_dir, settings))
    q = query.lower().strip()
    matches = []
    for t in catalog.get("tools", []):
        if asks and t.get("asks") != asks:
            continue
        if oss and t.get("oss") != oss:
            continue
        if claude and t.get("claude") != claude:
            continue
        hay = " ".join(str(t.get(k, "")) for k in ("id", "name", "kind", "note", "trick", "url")).lower()
        if not q or q in hay:
            matches.append(t)

    print(f"Found {len(matches)} matching entries:")
    for t in matches:
        trick = f" | Trick: {t['trick']}" if t.get("trick") else ""
        print(
            f"- {t['name']} [{t['id']}] ({t['kind']}, asks={t['asks']}, oss={t['oss']}, claude={t['claude']})\n"
            f"  URL: {t['url']}\n"
            f"  Note: {t['note']}{trick}"
        )
    return 0


def cmd_library(skill_dir: pathlib.Path) -> int:
    settings = load_json(skill_dir / "settings.json")
    lib_idx_path = resolve_rel(skill_dir, settings["paths"]["library_index"])
    lib_idx = load_json(lib_idx_path)
    print("Prompt Cowboy 360° — Local Templates Library")
    for tpl in lib_idx.get("templates", []):
        print(f"- [{tpl['id']}] ({tpl['mode']}) {tpl['title']} -> {tpl['file']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Prompt Cowboy 360° deterministic CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("verify", help="Verify catalog, JSON files, templates, frontmatter, and zero-price gate")
    sub.add_parser("stats", help="Show catalog summary statistics")
    sub.add_parser("library", help="List saved local templates")

    p_search = sub.add_parser("search", help="Search catalog.json without displaying prices")
    p_search.add_argument("query", nargs="?", default="", help="Search keyword")
    p_search.add_argument("--asks", choices=sorted(ALLOWED_ENUMS["asks"]))
    p_search.add_argument("--oss", choices=sorted(ALLOWED_ENUMS["oss"]))
    p_search.add_argument("--claude", choices=sorted(ALLOWED_ENUMS["claude"]))

    args = parser.parse_args()
    root, skill_dir = detect_layout(pathlib.Path(__file__))

    if args.command == "verify":
        return cmd_verify(root, skill_dir)
    if args.command == "stats":
        return cmd_stats(skill_dir)
    if args.command == "library":
        return cmd_library(skill_dir)
    if args.command == "search":
        return cmd_search(skill_dir, args.query, args.asks, args.oss, args.claude)
    return 1


if __name__ == "__main__":
    sys.exit(main())
