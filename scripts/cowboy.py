#!/usr/bin/env python3
"""Deterministic verifier, stats reporter, catalog search, and library CLI for prompt-cowboy-360."""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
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
    r"|\b\d+,\d{2}\b"
    r"|\b\d+\s*/\s*month\b"
)

SECRET_PATTERN = re.compile(
    r"\bsk-[A-Za-z0-9_-]{3,}\b"
    r"|\bgh[pousr]_[A-Za-z0-9]{16,}\b"
    r"|\bgithub_pat_[A-Za-z0-9_]{16,}\b"
    r"|\bAIza[0-9A-Za-z_-]{20,}\b"
    r"|\bag_[A-Za-z0-9_-]{16,}\b"
    r"|Bearer\s+[A-Za-z0-9._-]{16,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

ARABIC_DIACRITICS_RE = re.compile(r"[\u064b-\u065f\u0670\u0640]")
ARABIC_CHAR_MAP = str.maketrans({
    "أ": "ا",
    "إ": "ا",
    "آ": "ا",
    "ٱ": "ا",
    "ة": "ه",
    "ى": "ي",
    "ؤ": "و",
    "ئ": "ي",
})

SHARED_JUNCTION_SUBDIRS = ("memory", "library", "references")
EMAIL_GUARD_SUBDIRS = ("memory", "library")


def normalize_query(text: str | None) -> str:
    """Normalize Arabic and English search text for tolerant catalog matching."""
    if not text:
        return ""
    norm = text.lower()
    norm = ARABIC_DIACRITICS_RE.sub("", norm)
    norm = norm.translate(ARABIC_CHAR_MAP)
    norm = re.sub(r"[^\w\s]|_", " ", norm)
    return re.sub(r"\s+", " ", norm).strip()


def _walk_resolved_files(base_dir: pathlib.Path, exts: set[str] | None = None) -> list[pathlib.Path]:
    """Walk base_dir via its resolved real path, explicitly traversing junctions/symlinks without cycles."""
    files: list[pathlib.Path] = []
    if not base_dir.exists():
        return files
    start = base_dir.resolve()
    if not start.is_dir():
        return files
    seen_dirs: set[pathlib.Path] = set()
    for cur_root, dirs, filenames in os.walk(start, followlinks=True):
        real_root = pathlib.Path(cur_root).resolve()
        if real_root in seen_dirs:
            dirs[:] = []
            continue
        seen_dirs.add(real_root)
        for fname in filenames:
            p = real_root / fname
            if exts is None or p.suffix.lower() in exts:
                files.append(p)
    return files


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


def collect_price_scan_targets(
    root: pathlib.Path,
    skill_dir: pathlib.Path,
    gist_rel: str = "data/sources/prompt-cowboy--5.md",
) -> list[pathlib.Path]:
    targets: set[pathlib.Path] = set()
    gist_resolved = (root / gist_rel).resolve()

    for sub in SHARED_JUNCTION_SUBDIRS:
        for f in _walk_resolved_files(skill_dir / sub):
            if f.resolve() != gist_resolved:
                targets.add(f.resolve())

    if root != skill_dir:
        for name in ("README.md", "CONTRIBUTING.md"):
            p = root / name
            if p.is_file():
                targets.add(p.resolve())
        for rel in (
            "data/catalog.json",
            "data/sources/verification-report.md",
            "data/sources/bridge-round-summary.md",
        ):
            p = root / rel
            if p.is_file() and p.resolve() != gist_resolved:
                targets.add(p.resolve())
        for folder in ("skills", "prompts", "platforms"):
            for f in _walk_resolved_files(root / folder):
                if f.resolve() != gist_resolved:
                    targets.add(f.resolve())
    else:
        for f in _walk_resolved_files(root, exts={".md", ".json", ".txt"}):
            if f.resolve() != gist_resolved:
                targets.add(f.resolve())
    return sorted(targets)


def collect_secret_scan_targets(
    root: pathlib.Path,
    skill_dir: pathlib.Path,
    gist_rel: str = "data/sources/prompt-cowboy--5.md",
) -> list[pathlib.Path]:
    targets = set(collect_price_scan_targets(root, skill_dir, gist_rel=gist_rel))
    for sub in SHARED_JUNCTION_SUBDIRS:
        for f in _walk_resolved_files(skill_dir / sub):
            targets.add(f.resolve())
    return sorted(targets)


def collect_email_scan_targets(skill_dir: pathlib.Path) -> list[pathlib.Path]:
    targets: set[pathlib.Path] = set()
    for sub in EMAIL_GUARD_SUBDIRS:
        for f in _walk_resolved_files(skill_dir / sub):
            targets.add(f.resolve())
    return sorted(targets)


def _run_git_ls_files(root: pathlib.Path, rel_path: str, error_unmatch: bool = False) -> tuple[int, str]:
    cmd = ["git", "-C", str(root), "ls-files"]
    if error_unmatch:
        cmd.append("--error-unmatch")
    cmd.append(rel_path)
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return proc.returncode, proc.stdout.strip()


def cmd_verify(root: pathlib.Path, skill_dir: pathlib.Path) -> int:
    errors: list[str] = []

    settings_path = skill_dir / "settings.json"
    try:
        settings = load_json(settings_path)
    except Exception as exc:
        print(f"[FAIL] settings.json invalid: {exc}")
        return 1

    paths_cfg = settings.get("paths", {})
    gist_rel = str(paths_cfg.get("gist_archive", "data/sources/prompt-cowboy--5.md"))
    min_tools = int(settings.get("catalog_min_tools", 135))

    for key in ("profile", "save_profile", "library_index", "question_bank", "frameworks_router", "trick_matrix"):
        rel = paths_cfg.get(key)
        if not rel:
            errors.append(f"settings.json missing paths.{key}")
            continue
        resolved = resolve_rel(skill_dir, rel)
        if not resolved.is_file():
            errors.append(f"Missing file for paths.{key}: {resolved}")
        elif resolved.suffix == ".json":
            try:
                data = load_json(resolved)
                if key == "profile" and isinstance(data, dict) and "learned_axes" in data:
                    errors.append("paths.profile (user-profile.json) must not contain learned_axes")
                if key == "save_profile" and (not isinstance(data, dict) or not isinstance(data.get("learned_axes"), list)):
                    errors.append("paths.save_profile (learned.json) must have learned_axes as a list")
            except Exception as exc:
                errors.append(f"Invalid JSON in {resolved}: {exc}")

    save_tpl_rel = paths_cfg.get("save_templates")
    if not save_tpl_rel:
        errors.append("settings.json missing paths.save_templates")
    else:
        save_tpl_dir = resolve_rel(skill_dir, save_tpl_rel)
        if not save_tpl_dir.is_dir():
            errors.append(f"Missing directory for paths.save_templates: {save_tpl_dir}")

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
    catalog: dict[str, Any] = {"tools": [], "dead_or_moved": []}
    try:
        cat_path = resolve_catalog(skill_dir, settings)
        catalog = load_json(cat_path)
        tools = catalog.get("tools", [])
        if len(tools) < min_tools:
            errors.append(f"Expected >= {min_tools} tools in catalog.json, found {len(tools)}")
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
            if "aliases" in tool and tool["aliases"] is not None:
                aliases = tool["aliases"]
                if not isinstance(aliases, list) or not all(isinstance(a, str) for a in aliases):
                    errors.append(f"Tool '{tid}' aliases must be a list of strings")

        dead = catalog.get("dead_or_moved", [])
        if not isinstance(dead, list) or len(dead) == 0:
            errors.append("catalog.json missing non-empty dead_or_moved array")
        else:
            seen_dead_ids: set[str] = set()
            for idx, entry in enumerate(dead):
                did = entry.get("id")
                if not isinstance(did, str) or not did.strip():
                    errors.append(f"dead_or_moved[{idx}] missing non-empty id")
                    continue
                if did in seen_dead_ids:
                    errors.append(f"Duplicate dead_or_moved id in catalog.json: {did}")
                seen_dead_ids.add(did)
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
    for target in collect_price_scan_targets(root, skill_dir, gist_rel=gist_rel):
        try:
            text = target.read_text(encoding="utf-8")
        except Exception as exc:
            errors.append(f"Could not read {target} for price scan: {exc}")
            continue
        hits = PRICE_PATTERN.findall(text)
        if hits:
            errors.append(f"Price pattern found in {target}: {', '.join(hits[:5])}")

    # Zero-Secret & PII Gate
    for target in collect_secret_scan_targets(root, skill_dir, gist_rel=gist_rel):
        try:
            text = target.read_text(encoding="utf-8")
        except Exception as exc:
            errors.append(f"Could not read {target} for secret scan: {exc}")
            continue
        shits = SECRET_PATTERN.findall(text)
        if shits:
            errors.append(f"Secret/token pattern found in {target}: {', '.join(shits[:3])}")

    for target in collect_email_scan_targets(skill_dir):
        try:
            text = target.read_text(encoding="utf-8")
        except Exception as exc:
            errors.append(f"Could not read {target} for email PII scan: {exc}")
            continue
        ehits = EMAIL_PATTERN.findall(text)
        if ehits:
            errors.append(f"Email PII found in {target}: {', '.join(ehits[:3])}")

    # Git-tracking rules apply ONLY in repo layout with .git present
    if root != skill_dir and (root / ".git").exists():
        gi_path = root / ".gitignore"
        gi_entries: set[str] = set()
        if not gi_path.is_file():
            errors.append("Missing .gitignore in git repository root")
        else:
            for line in gi_path.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if stripped and not stripped.startswith("#"):
                    gi_entries.add(stripped.lstrip("/").rstrip("/"))

        root_resolved = root.resolve()
        if paths_cfg.get("save_profile"):
            sp_rel = resolve_rel(skill_dir, paths_cfg["save_profile"]).relative_to(root_resolved).as_posix()
            rc, _ = _run_git_ls_files(root, sp_rel, error_unmatch=True)
            if rc != 0:
                errors.append(f"paths.save_profile ({sp_rel}) must be tracked by git")

        if save_tpl_rel:
            st_rel = resolve_rel(skill_dir, save_tpl_rel).relative_to(root_resolved).as_posix()
            rc, out = _run_git_ls_files(root, st_rel, error_unmatch=False)
            if rc != 0 or not out:
                errors.append(f"paths.save_templates ({st_rel}) must have at least one git-tracked file (e.g. .gitkeep)")

        local_rel_cfg = str(paths_cfg.get("profile_local", "./memory/user-profile.local.json"))
        local_rel = resolve_rel(skill_dir, local_rel_cfg).relative_to(root_resolved).as_posix()
        for untracked_rel in (gist_rel, local_rel):
            norm_rel = untracked_rel.lstrip("/").rstrip("/")
            if norm_rel not in gi_entries:
                errors.append(f"{untracked_rel} must be listed in .gitignore")
            rc, out = _run_git_ls_files(root, untracked_rel, error_unmatch=False)
            if rc == 0 and out:
                errors.append(f"{untracked_rel} must NOT be tracked by git")

    if errors:
        print("[FAIL] Verification failed:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(
        f"[OK] All checks passed! Tools={len(catalog['tools'])}, "
        f"Dead/Moved={len(catalog['dead_or_moved'])}, Zero-Price-Gate=CLEAN, "
        f"Zero-Secret-Gate=CLEAN, SkillRoot={skill_dir}"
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
    nq = normalize_query(query)
    nq_compact = nq.replace(" ", "")
    matches = []
    for t in catalog.get("tools", []):
        if asks and t.get("asks") != asks:
            continue
        if oss and t.get("oss") != oss:
            continue
        if claude and t.get("claude") != claude:
            continue
        aliases_txt = " ".join(t.get("aliases") or [])
        hay_raw = " ".join(
            [str(t.get(k, "")) for k in ("id", "name", "kind", "note", "trick", "url")] + [aliases_txt]
        )
        hay_norm = normalize_query(hay_raw)
        hay_compact = hay_norm.replace(" ", "")
        if not nq or (nq in hay_norm) or (nq_compact in hay_compact):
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
    paths_cfg = settings.get("paths", {})
    lib_idx_path = resolve_rel(skill_dir, paths_cfg["library_index"])
    lib_idx = load_json(lib_idx_path)
    print("Prompt Cowboy 360° — Local Templates Library")
    for tpl in lib_idx.get("templates", []):
        print(f"- [{tpl['id']}] ({tpl['mode']}) {tpl['title']} -> {tpl['file']}")

    save_tpl_rel = paths_cfg.get("save_templates")
    if save_tpl_rel:
        user_tpl_dir = resolve_rel(skill_dir, save_tpl_rel)
        user_mds = sorted(p for p in user_tpl_dir.glob("*.md") if p.is_file()) if user_tpl_dir.is_dir() else []
        print("User Shared Templates (library/user-templates):")
        if not user_mds:
            print("- (none saved yet)")
        else:
            for p in user_mds:
                print(f"- [user:{p.stem}] {p.name}")
    return 0


def cmd_check_links(skill_dir: pathlib.Path, timeout: float = 7.0) -> int:
    settings = load_json(skill_dir / "settings.json")
    catalog = load_json(resolve_catalog(skill_dir, settings))
    tools = catalog.get("tools", [])
    ctx = ssl.create_default_context()
    ok_count = 0
    bad: list[tuple[str, str, str]] = []

    for t in tools:
        url = str(t.get("url", ""))
        tid = str(t.get("id", ""))
        status_str = "ERR"
        for method in ("HEAD", "GET"):
            try:
                req = urllib.request.Request(
                    url,
                    method=method,
                    headers={"User-Agent": "prompt-cowboy-link-check/1.1"},
                )
                with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                    status_str = str(resp.status)
                    break
            except urllib.error.HTTPError as exc:
                status_str = str(exc.code)
                if method == "HEAD" and exc.code in (403, 405):
                    continue
                break
            except Exception as exc:
                status_str = f"ERR:{type(exc).__name__}"
                break

        if status_str.startswith("2") or status_str.startswith("3"):
            ok_count += 1
        else:
            bad.append((tid, status_str, url))

    print(f"Link check summary: {ok_count}/{len(tools)} reachable, {len(bad)} non-2xx/3xx")
    for tid, st, url in bad:
        print(f"- [{tid}] {st} -> {url}")
    return 0 if not bad else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Prompt Cowboy 360° deterministic CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("verify", help="Verify catalog, JSON files, templates, frontmatter, price/secret gates")
    sub.add_parser("stats", help="Show catalog summary statistics")
    sub.add_parser("library", help="List saved local and user templates")

    p_search = sub.add_parser("search", help="Search catalog.json without displaying prices")
    p_search.add_argument("query", nargs="?", default="", help="Search keyword")
    p_search.add_argument("--asks", choices=sorted(ALLOWED_ENUMS["asks"]))
    p_search.add_argument("--oss", choices=sorted(ALLOWED_ENUMS["oss"]))
    p_search.add_argument("--claude", choices=sorted(ALLOWED_ENUMS["claude"]))

    p_links = sub.add_parser("check-links", help="Run live HTTP link check across catalog.json URLs")
    p_links.add_argument("--timeout", type=float, default=7.0, help="HTTP request timeout in seconds")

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
    if args.command == "check-links":
        return cmd_check_links(skill_dir, timeout=args.timeout)
    return 1


if __name__ == "__main__":
    sys.exit(main())
