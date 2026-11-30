#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SKILL_NAME="prompt-cowboy"
SKILL_SRC="$REPO_ROOT/skills/$SKILL_NAME"
CATALOG_SRC="$REPO_ROOT/data/catalog.json"
CLI_SRC="$REPO_ROOT/scripts/cowboy.py"
SHARED_SUBDIRS=("memory" "library" "references")

ANTIGRAVITY_ROOT="${HOME}/.gemini/config/skills"
OPENCODE_ROOT="${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills"
CLAUDE_ROOT="${HOME}/.claude/skills"

DO_AGY=0
DO_OC=0
DO_CLAUDE=0
DO_ALL=0
DO_UNINSTALL=0
DO_LINK=0
DO_COPY=0

for arg in "$@"; do
  case "$arg" in
    --antigravity) DO_AGY=1 ;;
    --opencode) DO_OC=1 ;;
    --claude) DO_CLAUDE=1 ;;
    --all) DO_ALL=1 ;;
    --uninstall) DO_UNINSTALL=1 ;;
    --link) DO_LINK=1 ;;
    --copy) DO_COPY=1 ;;
    *)
      echo "Unknown option: $arg" >&2
      echo "Usage: $0 [--antigravity] [--opencode] [--claude] [--all] [--link|--copy] [--uninstall]" >&2
      exit 1
      ;;
  esac
done

if [ "$DO_LINK" -eq 1 ] && [ "$DO_COPY" -eq 1 ]; then
  echo "Error: specify either --link or --copy, not both." >&2
  exit 1
fi

USE_LINK=1
[ "$DO_COPY" -eq 1 ] && USE_LINK=0

if [ "$DO_ALL" -eq 1 ]; then
  DO_AGY=1
  DO_OC=1
  DO_CLAUDE=1
elif [ "$DO_AGY" -eq 0 ] && [ "$DO_OC" -eq 0 ] && [ "$DO_CLAUDE" -eq 0 ]; then
  DO_AGY=1
fi

is_shared_subdir() {
  local name="$1"
  for s in "${SHARED_SUBDIRS[@]}"; do
    [ "$s" = "$name" ] && return 0
  done
  return 1
}

copy_real_tree_safe() {
  local src="$1"
  local dst="$2"
  [ -L "$src" ] && return 0
  if [ -d "$src" ]; then
    mkdir -p "$dst"
    local entry base
    while IFS= read -r -d '' entry; do
      base="$(basename "$entry")"
      [ -L "$entry" ] && continue
      if [ -d "$entry" ]; then
        copy_real_tree_safe "$entry" "$dst/$base"
      elif [ -f "$entry" ]; then
        cp "$entry" "$dst/$base"
      fi
    done < <(find "$src" -mindepth 1 -maxdepth 1 -print0)
  elif [ -f "$src" ]; then
    cp "$src" "$dst"
  fi
}

remove_tree_safe() {
  local target="$1"
  if [ -L "$target" ]; then
    rm -f "$target"
    return 0
  fi
  if [ -d "$target" ]; then
    local entry
    while IFS= read -r -d '' entry; do
      remove_tree_safe "$entry"
    done < <(find "$target" -mindepth 1 -maxdepth 1 -print0)
    rmdir "$target"
  elif [ -e "$target" ]; then
    rm -f "$target"
  fi
}

prune_backups() {
  local backup_dir="$1"
  local prefix="$2"
  local keep="${3:-2}"
  [ -d "$backup_dir" ] || return 0
  local count=0
  local b
  while IFS= read -r b; do
    [ -n "$b" ] || continue
    count=$((count + 1))
    if [ "$count" -gt "$keep" ]; then
      remove_tree_safe "$backup_dir/$b"
    fi
  done < <(ls -1 "$backup_dir" 2>/dev/null | grep "^${prefix}" | sort -r)
}

backup_and_remove() {
  local dst="$1"
  local skills_base="$2"
  if [ -L "$dst" ]; then
    rm -f "$dst"
    echo "[prompt-cowboy] Detached existing symlink: $dst"
    return 0
  fi
  if [ -e "$dst" ]; then
    local backup_root="$skills_base/.backups"
    mkdir -p "$backup_root"
    local ts
    ts="$(date +%Y%m%d_%H%M%S)"
    local bak="$backup_root/${SKILL_NAME}_${ts}"
    [ -e "$bak" ] && bak="${bak}_$$"
    copy_real_tree_safe "$dst" "$bak"
    echo "[prompt-cowboy] Backed up existing install to: $bak"
    prune_backups "$backup_root" "${SKILL_NAME}_" 2
    remove_tree_safe "$dst"
  fi
}

install_target() {
  local skills_base="$1"
  local label="$2"
  local dst="$skills_base/$SKILL_NAME"
  mkdir -p "$skills_base"

  local preserve_root=""
  if [ "$USE_LINK" -eq 0 ] && [ -d "$dst" ] && [ ! -L "$dst" ]; then
    local has_learned=0
    local has_tpls=0
    [ ! -L "$dst/memory" ] && [ -f "$dst/memory/learned.json" ] && has_learned=1
    [ ! -L "$dst/library" ] && [ ! -L "$dst/library/user-templates" ] && [ -d "$dst/library/user-templates" ] && has_tpls=1
    if [ "$has_learned" -eq 1 ] || [ "$has_tpls" -eq 1 ]; then
      preserve_root="$(mktemp -d)"
      if [ "$has_learned" -eq 1 ]; then
        cp "$dst/memory/learned.json" "$preserve_root/learned.json"
      fi
      if [ "$has_tpls" -eq 1 ]; then
        mkdir -p "$preserve_root/user-templates"
        find "$dst/library/user-templates" -maxdepth 1 -type f ! -name ".gitkeep" -exec cp {} "$preserve_root/user-templates/" \;
      fi
    fi
  fi

  backup_and_remove "$dst" "$skills_base"

  if [ "$USE_LINK" -eq 1 ]; then
    mkdir -p "$dst"
    local entry base
    while IFS= read -r -d '' entry; do
      base="$(basename "$entry")"
      if [ -f "$entry" ]; then
        cp "$entry" "$dst/$base"
      elif [ -d "$entry" ]; then
        if is_shared_subdir "$base"; then
          ln -s "$entry" "$dst/$base"
        else
          copy_real_tree_safe "$entry" "$dst/$base"
        fi
      fi
    done < <(find "$SKILL_SRC" -mindepth 1 -maxdepth 1 -print0)
  else
    copy_real_tree_safe "$SKILL_SRC" "$dst"
  fi

  mkdir -p "$dst/data" "$dst/scripts"
  [ -f "$CATALOG_SRC" ] && cp "$CATALOG_SRC" "$dst/data/catalog.json"
  [ -f "$CLI_SRC" ] && cp "$CLI_SRC" "$dst/scripts/cowboy.py"

  if [ -n "$preserve_root" ] && [ -d "$preserve_root" ]; then
    if [ -f "$preserve_root/learned.json" ]; then
      mkdir -p "$dst/memory"
      cp "$preserve_root/learned.json" "$dst/memory/learned.json"
    fi
    if [ -d "$preserve_root/user-templates" ]; then
      mkdir -p "$dst/library/user-templates"
      find "$preserve_root/user-templates" -maxdepth 1 -type f -exec cp {} "$dst/library/user-templates/" \;
    fi
    rm -rf "$preserve_root"
  fi

  local mode_tag="Link"
  [ "$USE_LINK" -eq 0 ] && mode_tag="Copy"
  echo "[prompt-cowboy] Installed ($label, Mode=$mode_tag) -> $dst"
}

uninstall_target() {
  local skills_base="$1"
  local label="$2"
  local dst="$skills_base/$SKILL_NAME"
  if [ -L "$dst" ] || [ -e "$dst" ]; then
    backup_and_remove "$dst" "$skills_base"
    echo "[prompt-cowboy] Uninstalled ($label) from $dst"
  else
    echo "[prompt-cowboy] Not found ($label): $dst"
  fi
}

run_for() {
  local base="$1"
  local label="$2"
  if [ "$DO_UNINSTALL" -eq 1 ]; then
    uninstall_target "$base" "$label"
  else
    install_target "$base" "$label"
  fi
}

[ "$DO_AGY" -eq 1 ] && run_for "$ANTIGRAVITY_ROOT" "Antigravity"
[ "$DO_OC" -eq 1 ] && run_for "$OPENCODE_ROOT" "OpenCode"
[ "$DO_CLAUDE" -eq 1 ] && run_for "$CLAUDE_ROOT" "Claude Code"
