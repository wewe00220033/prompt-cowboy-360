#!/usr/bin/env python3
"""Deterministic verifier, stats reporter, catalog search, and library CLI for prompt-cowboy-360."""

from __future__ import annotations

import argparse
import concurrent.futures
import ipaddress
import json
import os
import pathlib
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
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

ALLOWED_FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}

ALLOWED_STATUS_VALUES = {"200", "timeout", "unverified"}

PRICE_PATTERN = re.compile(
    r"\$\s*\d[\d,.]*"
    r"|€\s*\d[\d,.]*|\d[\d,.]*\s*€"
    r"|£\s*\d[\d,.]*|\d[\d,.]*\s*£"
    r"|\bUSD\s*\d[\d,.]*|\b\d[\d,.]*\s*USD\b"
    r"|\bEUR\s*\d[\d,.]*|\b\d[\d,.]*\s*EUR\b"
    r"|\bEGP\s*\d[\d,.]*|\b\d[\d,.]*\s*EGP\b"
    r"|\b\d[\d,.]*\s*(?:جنيه|ج\.م)\b"
    r"|/pricing\b"
    r"|\b\d+\s*/\s*(?:month|mo|year|yr)\b",
    re.IGNORECASE,
)

SECRET_PATTERN = re.compile(
    r"\bsk-[A-Za-z0-9_-]{3,}\b"
    r"|\bgh[pousr]_[A-Za-z0-9]{16,}\b"
    r"|\bgithub_pat_[A-Za-z0-9_]{16,}\b"
    r"|\bAIza[0-9A-Za-z_-]{20,}\b"
    r"|\bag_[A-Za-z0-9_-]{16,}\b"
    r"|\bAKIA[0-9A-Z]{16}\b"
    r"|\bxox[baprs]-[A-Za-z0-9-]{10,}\b"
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


def _extract_json_strings(obj: Any) -> list[str]:
    """Recursively extract all keys and string values from parsed JSON."""
    out: list[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, list):
        for item in obj:
            out.extend(_extract_json_strings(item))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                out.append(k)
            out.extend(_extract_json_strings(v))
    return out


def _line_numbers_for_pattern(text: str, pattern: re.Pattern[str]) -> tuple[int, list[int]]:
    """Count regex matches and capture affected line numbers without returning raw matched values."""
    total = 0
    lines_hit: list[int] = []
    for idx, line in enumerate(text.splitlines(), 1):
        hits = pattern.findall(line)
        if hits:
            total += len(hits)
            if len(lines_hit) < 5:
                lines_hit.append(idx)
    return total, lines_hit


def scan_text_redacted(
    text: str,
    label: str,
    *,
    is_json: bool = False,
    check_price: bool = False,
    check_secret: bool = False,
    check_email: bool = False,
) -> list[str]:
    """Scan raw and JSON-decoded text for disallowed patterns without leaking matched values."""
    findings: list[str] = []
    decoded_text = ""
    if is_json:
        try:
            decoded_text = "\n".join(_extract_json_strings(json.loads(text)))
        except Exception:
            decoded_text = ""

    checks = (
        (check_price, PRICE_PATTERN, "Price pattern found"),
        (check_secret, SECRET_PATTERN, "Secret/token pattern found"),
        (check_email, EMAIL_PATTERN, "Email PII found"),
    )
    for enabled, pattern, prefix in checks:
        if not enabled:
            continue
        raw_count, raw_lines = _line_numbers_for_pattern(text, pattern)
        if raw_count > 0:
            lines_str = ",".join(str(n) for n in raw_lines)
            findings.append(f"{prefix} in {label} (lines {lines_str}; {raw_count} match(es) redacted)")
        elif decoded_text:
            dec_count, _ = _line_numbers_for_pattern(decoded_text, pattern)
            if dec_count > 0:
                findings.append(f"{prefix} in {label} (decoded JSON; {dec_count} match(es) redacted)")
    return findings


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


def parse_frontmatter_fields(skill_md_path: pathlib.Path) -> tuple[str, dict[str, str]]:
    """Parse SKILL.md frontmatter top-level keys and enforce 100-line budget."""
    raw_text = skill_md_path.read_text(encoding="utf-8")
    lines = raw_text.splitlines()
    if len(lines) > 100:
        raise ValueError(f"SKILL.md exceeds 100-line budget ({len(lines)} lines)")
    fm = parse_frontmatter(skill_md_path)
    fields: dict[str, list[str]] = {}
    current_key: str | None = None
    for line in fm.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[:1].isspace():
            m = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
            if not m:
                raise ValueError(f"Invalid YAML frontmatter line: {line}")
            current_key = m.group(1)
            if current_key in fields:
                raise ValueError(f"Duplicate frontmatter key: {current_key}")
            val = m.group(2).strip()
            fields[current_key] = [] if val in (">-", ">", "|-", "|", "") else [val]
        elif current_key is not None:
            fields[current_key].append(line.strip())
    return fm, {k: " ".join(v).strip() for k, v in fields.items()}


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
        cat_p = root / "data" / "catalog.json"
        if cat_p.is_file() and cat_p.resolve() != gist_resolved:
            targets.add(cat_p.resolve())
        for f in _walk_resolved_files(root / "data" / "sources"):
            if f.resolve() != gist_resolved:
                targets.add(f.resolve())
        for folder in ("skills", "prompts", "platforms", "docs", "commands"):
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


def _run_gate_scan(
    targets: list[pathlib.Path],
    errors: list[str],
    *,
    label_desc: str,
    check_price: bool = False,
    check_secret: bool = False,
    check_email: bool = False,
) -> None:
    """Read target files and append redacted gate violations without leaking matched text."""
    for target in targets:
        try:
            text = target.read_text(encoding="utf-8")
        except Exception as exc:
            errors.append(f"Could not read {target} for {label_desc}: {exc}")
            continue
        is_json = target.suffix.lower() == ".json"
        errors.extend(
            scan_text_redacted(
                text,
                str(target),
                is_json=is_json,
                check_price=check_price,
                check_secret=check_secret,
                check_email=check_email,
            )
        )


def _rel_to_repo_or_err(
    path: pathlib.Path,
    root_resolved: pathlib.Path,
    label: str,
    errors: list[str],
) -> str | None:
    """Compute POSIX path relative to repo root, recording a clean error on outside symlinks."""
    try:
        return path.relative_to(root_resolved).as_posix()
    except ValueError:
        errors.append(f"{label} resolves outside repository root: {path}")
        return None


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
                if key == "save_profile":
                    if not isinstance(data, dict) or not isinstance(data.get("learned_axes"), list):
                        errors.append("paths.save_profile (learned.json) must have learned_axes as a list")
                    if not resolved.read_bytes().endswith(b"\n"):
                        errors.append("paths.save_profile (learned.json) must end with LF newline")
            except Exception as exc:
                errors.append(f"Invalid JSON in {resolved}: {exc}")

    local_rel_cfg = str(paths_cfg.get("profile_local", "./memory/user-profile.local.json"))
    local_resolved = resolve_rel(skill_dir, local_rel_cfg)
    if local_resolved.exists():
        if not local_resolved.is_file():
            errors.append(f"paths.profile_local is not a regular file: {local_resolved}")
        else:
            try:
                local_data = load_json(local_resolved)
                if not isinstance(local_data, dict):
                    errors.append(f"paths.profile_local ({local_resolved}) must contain a JSON object")
            except Exception as exc:
                errors.append(f"Invalid JSON in {local_resolved}: {exc}")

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
        seen_urls: set[str] = set()
        for idx, tool in enumerate(tools):
            tid = tool.get("id")
            if not isinstance(tid, str) or not tid.strip():
                errors.append(f"Tool at index {idx} missing id")
                continue
            if tid in seen_ids:
                errors.append(f"Duplicate tool id in catalog.json: {tid}")
            seen_ids.add(tid)

            for req_field in ("name", "url", "kind", "status", "note"):
                val = tool.get(req_field)
                if not isinstance(val, str) or not val.strip():
                    errors.append(f"Tool '{tid}' missing non-empty {req_field}")

            turl = tool.get("url")
            if isinstance(turl, str) and turl.strip():
                norm_url = turl.strip().rstrip("/").lower()
                if norm_url in seen_urls:
                    errors.append(f"Duplicate tool url in catalog.json: {turl}")
                seen_urls.add(norm_url)

            status_val = tool.get("status")
            if isinstance(status_val, str) and status_val.strip():
                if status_val not in ALLOWED_STATUS_VALUES and not status_val.startswith("redirect:"):
                    errors.append(f"Tool '{tid}' has invalid status='{status_val}'")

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
                for req_dead in ("url", "reason"):
                    dval = entry.get(req_dead)
                    if not isinstance(dval, str) or not dval.strip():
                        errors.append(f"dead_or_moved '{did}' missing non-empty {req_dead}")
    except Exception as exc:
        errors.append(f"catalog.json check failed: {exc}")

    # Verify SKILL.md frontmatter and line/char budgets
    try:
        fm, fm_fields = parse_frontmatter_fields(skill_dir / "SKILL.md")
        extra_keys = sorted(set(fm_fields) - ALLOWED_FRONTMATTER_KEYS)
        if extra_keys:
            errors.append(f"SKILL.md frontmatter has disallowed key(s): {', '.join(extra_keys)}")
        if fm_fields.get("name") != "prompt-cowboy":
            errors.append("SKILL.md frontmatter missing 'name: prompt-cowboy'")
        if fm_fields.get("license") != "MIT":
            errors.append("SKILL.md frontmatter missing 'license: MIT'")
        desc_val = fm_fields.get("description", "")
        if not desc_val:
            errors.append("SKILL.md frontmatter missing non-empty 'description'")
        elif len(desc_val) > 1024:
            errors.append(f"SKILL.md description exceeds 1024 chars ({len(desc_val)})")
        if "قفّل" in fm or "/lock360" in fm:
            errors.append("SKILL.md frontmatter collides with lock360 triggers")
    except Exception as exc:
        errors.append(f"SKILL.md check failed: {exc}")

    # Zero-Price Gate
    _run_gate_scan(
        collect_price_scan_targets(root, skill_dir, gist_rel=gist_rel),
        errors,
        label_desc="price scan",
        check_price=True,
    )

    # Zero-Secret & PII Gate (redacted output + JSON decoded scan)
    _run_gate_scan(
        collect_secret_scan_targets(root, skill_dir, gist_rel=gist_rel),
        errors,
        label_desc="secret scan",
        check_secret=True,
    )
    _run_gate_scan(
        collect_email_scan_targets(skill_dir),
        errors,
        label_desc="email PII scan",
        check_email=True,
    )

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
            sp_rel = _rel_to_repo_or_err(
                resolve_rel(skill_dir, paths_cfg["save_profile"]),
                root_resolved,
                "paths.save_profile",
                errors,
            )
            if sp_rel is not None:
                rc, _ = _run_git_ls_files(root, sp_rel, error_unmatch=True)
                if rc != 0:
                    errors.append(f"paths.save_profile ({sp_rel}) must be tracked by git")

        if save_tpl_rel:
            st_rel = _rel_to_repo_or_err(
                resolve_rel(skill_dir, save_tpl_rel),
                root_resolved,
                "paths.save_templates",
                errors,
            )
            if st_rel is not None:
                rc, out = _run_git_ls_files(root, st_rel, error_unmatch=False)
                if rc != 0 or not out:
                    errors.append(f"paths.save_templates ({st_rel}) must have at least one git-tracked file (e.g. .gitkeep)")

        local_rel = _rel_to_repo_or_err(
            local_resolved,
            root_resolved,
            "paths.profile_local",
            errors,
        )
        untracked_rels: list[str] = [gist_rel]
        if local_rel is not None:
            untracked_rels.append(local_rel)
        for untracked_rel in untracked_rels:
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
        user_mds = (
            sorted(p for p in user_tpl_dir.rglob("*.md") if p.is_file() and p.name != ".gitkeep")
            if user_tpl_dir.is_dir()
            else []
        )
        print("User Shared Templates (library/user-templates):")
        if not user_mds:
            print("- (none saved yet)")
        else:
            for p in user_mds:
                rel_p = p.relative_to(user_tpl_dir)
                print(f"- [user:{rel_p.with_suffix('').as_posix()}] {rel_p.as_posix()}")
    return 0


def _ensure_public_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address, url: str) -> None:
    if (
        ip_obj.is_loopback
        or ip_obj.is_private
        or ip_obj.is_link_local
        or ip_obj.is_reserved
        or ip_obj.is_multicast
        or ip_obj.is_unspecified
    ):
        raise ValueError(f"Blocked non-public IP {ip_obj} for URL: {url}")


def validate_public_http_url(url: str) -> None:
    """Validate URL uses http/https without credentials and resolves strictly to public IP addresses."""
    parsed = urllib.parse.urlsplit(url)
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"Blocked unsupported URL scheme or host: {url}")
    if parsed.username or parsed.password:
        raise ValueError(f"Blocked credentials in URL: {url}")

    host = parsed.hostname.strip("[]")
    try:
        literal_ip = ipaddress.ip_address(host)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        _ensure_public_ip(literal_ip, url)
        return

    port = parsed.port or (443 if scheme == "https" else 80)
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not infos:
        raise ValueError(f"No addresses resolved for URL: {url}")
    for info in infos:
        sockaddr = info[4]
        raw_ip = str(sockaddr[0]).split("%", 1)[0]
        _ensure_public_ip(ipaddress.ip_address(raw_ip), url)


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Redirect handler that re-validates every redirect destination against SSRF rules."""

    def redirect_request(self, req: urllib.request.Request, fp: Any, code: int, msg: str, headers: Any, newurl: str):
        next_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if next_req is not None:
            validate_public_http_url(next_req.full_url)
        return next_req


def _check_single_link(tool: dict[str, Any], timeout: float, ctx: ssl.SSLContext) -> tuple[str, str, str]:
    url = str(tool.get("url", ""))
    tid = str(tool.get("id", ""))
    status_str = "ERR"
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=ctx),
        SafeRedirectHandler(),
    )
    for method in ("HEAD", "GET"):
        try:
            validate_public_http_url(url)
            req = urllib.request.Request(
                url,
                method=method,
                headers={"User-Agent": "prompt-cowboy-link-check/1.3"},
            )
            with opener.open(req, timeout=timeout) as resp:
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
    return tid, status_str, url


def cmd_check_links(skill_dir: pathlib.Path, timeout: float = 7.0, workers: int = 8) -> int:
    settings = load_json(skill_dir / "settings.json")
    catalog = load_json(resolve_catalog(skill_dir, settings))
    tools = catalog.get("tools", [])
    ctx = ssl.create_default_context()
    workers = max(1, min(32, workers))

    if workers == 1 or len(tools) <= 1:
        results = [_check_single_link(t, timeout, ctx) for t in tools]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(lambda t: _check_single_link(t, timeout, ctx), tools))

    ok_count = 0
    bad: list[tuple[str, str, str]] = []
    for tid, status_str, url in results:
        if status_str.startswith("2") or status_str.startswith("3"):
            ok_count += 1
        else:
            bad.append((tid, status_str, url))

    print(f"Link check summary: {ok_count}/{len(tools)} reachable, {len(bad)} non-2xx/3xx")
    for tid, st, url in bad:
        print(f"- [{tid}] {st} -> {url}")
    return 0 if not bad else 1


def _acquire_lock(lock_path: pathlib.Path, retries: int = 25) -> None:
    for _ in range(retries):
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            return
        except FileExistsError:
            time.sleep(0.02)
    raise TimeoutError(f"Could not acquire lock file: {lock_path}")


def _atomic_write_text(target: pathlib.Path, content: str) -> None:
    """Atomically write UTF-8 LF text via lock + same-dir temp file + fsync + os.replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink():
        raise ValueError(f"Refusing to write through file symlink: {target}")
    if not content.endswith("\n"):
        content += "\n"
    lock_path = target.parent / f".{target.name}.lock"
    _acquire_lock(lock_path)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = handle.name
            handle.write(content.encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
        tmp_path = None
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        try:
            lock_path.unlink(missing_ok=True)
        except OSError:
            pass


def _is_same_or_inside(path: pathlib.Path, base: pathlib.Path) -> bool:
    return path == base or base in path.parents


def _fail_if_blocked_by_gates(
    text: str,
    label: str,
    *,
    is_json: bool = False,
) -> list[str]:
    return scan_text_redacted(
        text,
        label,
        is_json=is_json,
        check_price=True,
        check_secret=True,
        check_email=True,
    )


def cmd_save(
    skill_dir: pathlib.Path,
    axis: str | None = None,
    template_src: str | None = None,
    name: str | None = None,
    local_only: bool = False,
) -> int:
    """Atomically save a deduplicated preference axis or user template after full security gating."""
    if not axis and not template_src:
        print("[FAIL] Provide --axis and/or --template to save.")
        return 1
    if local_only and not axis:
        print("[FAIL] --local is only valid together with --axis.")
        return 1

    settings = load_json(skill_dir / "settings.json")
    paths_cfg = settings.get("paths", {})
    protected_targets = {
        resolve_rel(skill_dir, paths_cfg.get("profile", "./memory/user-profile.json")),
        resolve_rel(skill_dir, paths_cfg.get("library_index", "./library/index.json")),
        (skill_dir / "library" / "templates").resolve(),
        (skill_dir / "settings.json").resolve(),
    }

    if axis is not None:
        axis_clean = axis.strip()
        if not axis_clean:
            print("[FAIL] --axis text must not be empty.")
            return 1
        hits = _fail_if_blocked_by_gates(axis_clean, "save --axis", is_json=False)
        if hits:
            print("[FAIL] Save blocked by security/price gate:")
            for h in hits:
                print(f"  - {h}")
            return 1

        rel_key = "profile_local" if local_only else "save_profile"
        default_rel = "./memory/user-profile.local.json" if local_only else "./memory/learned.json"
        rel_str = str(paths_cfg.get(rel_key, default_rel))
        raw_leaf = skill_dir / rel_str
        target = raw_leaf.parent.resolve() / raw_leaf.name

        if raw_leaf.is_symlink() or target.is_symlink():
            print(f"[FAIL] Refusing to overwrite file symlink: {raw_leaf}")
            return 1
        target_canon = target.resolve() if target.exists() else target.parent.resolve() / target.name
        if any(_is_same_or_inside(target_canon, p) for p in protected_targets):
            print(f"[FAIL] Refusing to modify protected read-only file: {target}")
            return 1

        if target.exists():
            try:
                payload = load_json(target)
            except Exception as exc:
                print(f"[FAIL] Existing target JSON is invalid ({target}): {exc}")
                return 1
            if not isinstance(payload, dict):
                print(f"[FAIL] Target JSON root must be an object: {target}")
                return 1
        else:
            if not local_only:
                print(f"[FAIL] Shared memory file missing: {target}")
                return 1
            payload = {"schema_version": "1.0", "learned_axes": []}

        axes = payload.get("learned_axes")
        if axes is None and local_only:
            axes = []
            payload["learned_axes"] = axes
        if not isinstance(axes, list):
            print(f"[FAIL] Target field learned_axes must be a list: {target}")
            return 1

        added = axis_clean not in axes
        if added:
            axes.append(axis_clean)
        serialized = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        ser_hits = _fail_if_blocked_by_gates(serialized, str(target), is_json=True)
        if ser_hits:
            print("[FAIL] Save blocked by security/price gate:")
            for h in ser_hits:
                print(f"  - {h}")
            return 1

        try:
            _atomic_write_text(target, serialized)
        except Exception as exc:
            print(f"[FAIL] Atomic write failed for {target}: {exc}")
            return 1
        action = "Saved" if added else "Already present in"
        print(f"[OK] {action} {target} (learned_axes={len(axes)})")

    if template_src is not None:
        src_path = pathlib.Path(template_src)
        if not src_path.is_file():
            print(f"[FAIL] Template source file not found: {src_path}")
            return 1
        tpl_text = src_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if not tpl_text.strip():
            print(f"[FAIL] Template source file is empty: {src_path}")
            return 1
        tpl_hits = _fail_if_blocked_by_gates(tpl_text, src_path.name, is_json=False)
        if tpl_hits:
            print("[FAIL] Save blocked by security/price gate:")
            for h in tpl_hits:
                print(f"  - {h}")
            return 1

        slug = (name or src_path.stem).strip()
        if slug.lower().endswith(".md"):
            slug = slug[:-3]
        if slug.lower() == ".gitkeep" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", slug):
            print(f"[FAIL] Invalid template slug name '{slug}': use [A-Za-z0-9][A-Za-z0-9._-]{{0,63}}")
            return 1

        save_tpl_dir = resolve_rel(skill_dir, str(paths_cfg.get("save_templates", "./library/user-templates/")))
        dst_tpl = save_tpl_dir / f"{slug}.md"
        if dst_tpl.is_symlink() or any(_is_same_or_inside(dst_tpl.parent.resolve(), p) for p in protected_targets):
            print(f"[FAIL] Invalid or protected template destination: {dst_tpl}")
            return 1
        if dst_tpl.parent.resolve() != save_tpl_dir:
            print(f"[FAIL] Template path traversal rejected: {dst_tpl}")
            return 1

        try:
            _atomic_write_text(dst_tpl, tpl_text)
        except Exception as exc:
            print(f"[FAIL] Atomic write failed for {dst_tpl}: {exc}")
            return 1
        print(f"[OK] Saved user template -> {dst_tpl}")

    return 0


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
    p_links.add_argument("--workers", type=int, default=8, help="Concurrent HTTP workers (default: 8)")

    p_save = sub.add_parser("save", help="Atomically save an approved axis or user template with security gating")
    p_save.add_argument("--axis", help="Preference/rule string to append to learned_axes")
    p_save.add_argument("--template", help="Path to Markdown template file to save under user-templates")
    p_save.add_argument("--name", help="Optional safe template filename/slug (without .md)")
    p_save.add_argument("--local", action="store_true", help="Write --axis to private user-profile.local.json")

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
        return cmd_check_links(skill_dir, timeout=args.timeout, workers=args.workers)
    if args.command == "save":
        return cmd_save(skill_dir, axis=args.axis, template_src=args.template, name=args.name, local_only=args.local)
    return 1


if __name__ == "__main__":
    sys.exit(main())
