#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SKILL_NAME="prompt-cowboy"
SKILL_SRC="$REPO_ROOT/skills/$SKILL_NAME"
CATALOG_SRC="$REPO_ROOT/data/catalog.json"
CLI_SRC="$REPO_ROOT/scripts/cowboy.py"
COMMANDS_SRC="$REPO_ROOT/commands"
SHARED_SUBDIRS=("memory" "library" "references")

ANTIGRAVITY_ROOT="${ANTIGRAVITY_ROOT:-${HOME}/.gemini/config/skills}"
OPENCODE_ROOT="${OPENCODE_ROOT:-${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills}"
CLAUDE_ROOT="${CLAUDE_ROOT:-${HOME}/.claude/skills}"

ANTIGRAVITY_WORKFLOWS_ROOT="${ANTIGRAVITY_WORKFLOWS_ROOT:-}"
OPENCODE_COMMANDS_ROOT="${OPENCODE_COMMANDS_ROOT:-}"
CLAUDE_COMMANDS_ROOT="${CLAUDE_COMMANDS_ROOT:-}"

DO_AGY=0
DO_OC=0
DO_CLAUDE=0
DO_ALL=0
DO_UNINSTALL=0
DO_LINK=0
DO_COPY=0
DO_COMMANDS=0
DO_NO_COMMANDS=0

TEMP_PRESERVE_DIRS=()
cleanup_temp_dirs() {
  local d
  for d in ${TEMP_PRESERVE_DIRS[@]+"${TEMP_PRESERVE_DIRS[@]}"}; do
    [ -n "$d" ] && [ -d "$d" ] && rm -rf "$d" || true
  done
}
trap cleanup_temp_dirs EXIT

for arg in "$@"; do
  case "$arg" in
    --antigravity) DO_AGY=1 ;;
    --opencode) DO_OC=1 ;;
    --claude) DO_CLAUDE=1 ;;
    --all) DO_ALL=1 ;;
    --uninstall) DO_UNINSTALL=1 ;;
    --link) DO_LINK=1 ;;
    --copy) DO_COPY=1 ;;
    --commands) DO_COMMANDS=1 ;;
    --no-commands) DO_NO_COMMANDS=1 ;;
    *)
      echo "Unknown option: $arg" >&2
      echo "Usage: $0 [--antigravity] [--opencode] [--claude] [--all] [--link|--copy] [--commands|--no-commands] [--uninstall]" >&2
      exit 1
      ;;
  esac
done

if [ "$DO_LINK" -eq 1 ] && [ "$DO_COPY" -eq 1 ]; then
  echo "Error: specify either --link or --copy, not both." >&2
  exit 1
fi

if [ "$DO_COMMANDS" -eq 1 ] && [ "$DO_NO_COMMANDS" -eq 1 ]; then
  echo "Error: specify either --commands or --no-commands, not both." >&2
  exit 1
fi

USE_LINK=1
[ "$DO_COPY" -eq 1 ] && USE_LINK=0

USE_COMMANDS=1
[ "$DO_NO_COMMANDS" -eq 1 ] && USE_COMMANDS=0

if [ "$DO_UNINSTALL" -eq 0 ] && [ "$USE_LINK" -eq 1 ]; then
  case "$(uname -s 2>/dev/null || true)" in
    MINGW*|MSYS*|CYGWIN*)
      echo "Error: POSIX symlink not supported reliably in this Windows/MSYS shell (silent copy prevented). Use PowerShell: powershell -ExecutionPolicy Bypass -File scripts/install.ps1 -Link, or pass --copy." >&2
      exit 1
      ;;
  esac
fi

if [ "$DO_UNINSTALL" -eq 0 ] && [ ! -f "$SKILL_SRC/SKILL.md" ]; then
  echo "Error: Missing SKILL.md at $SKILL_SRC" >&2
  exit 1
fi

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
  local skip_name="${3:-}"
  [ -L "$src" ] && return 0
  if [ -d "$src" ]; then
    mkdir -p "$dst"
    local entry base
    while IFS= read -r -d '' entry; do
      base="$(basename "$entry")"
      [ -L "$entry" ] && continue
      [ -n "$skip_name" ] && [ "$base" = "$skip_name" ] && continue
      if [ -d "$entry" ]; then
        copy_real_tree_safe "$entry" "$dst/$base" "$skip_name"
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

LAST_BACKUP_DIR=""
backup_and_remove() {
  local dst="$1"
  local skills_base="$2"
  LAST_BACKUP_DIR=""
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
    LAST_BACKUP_DIR="$bak"
  fi
}

has_local_copy_data() {
  local dst="$1"
  if [ ! -L "$dst/memory" ] && [ ! -L "$dst/memory/user-profile.local.json" ] && [ -f "$dst/memory/user-profile.local.json" ]; then
    return 0
  fi
  if [ ! -L "$dst/library" ] && [ ! -L "$dst/library/user-templates" ] && [ -d "$dst/library/user-templates" ]; then
    local found_tpl
    found_tpl="$(find "$dst/library/user-templates" -type f ! -name '.gitkeep' ! -type l 2>/dev/null | head -n 1 || true)"
    [ -n "$found_tpl" ] && return 0
  fi
  if [ ! -L "$dst/memory" ] && [ ! -L "$dst/memory/learned.json" ] && [ -f "$dst/memory/learned.json" ] && [ -f "$SKILL_SRC/memory/learned.json" ]; then
    if ! cmp -s "$dst/memory/learned.json" "$SKILL_SRC/memory/learned.json" 2>/dev/null; then
      return 0
    fi
  fi
  return 1
}

resolve_command_dir_for() {
  local skills_base="$1"
  local label="$2"
  case "$label" in
    "Antigravity")
      if [ -n "$ANTIGRAVITY_WORKFLOWS_ROOT" ]; then
        echo "$ANTIGRAVITY_WORKFLOWS_ROOT"
      else
        echo "$(dirname "$skills_base")/workflows"
      fi
      ;;
    "OpenCode")
      if [ -n "$OPENCODE_COMMANDS_ROOT" ]; then
        echo "$OPENCODE_COMMANDS_ROOT"
      else
        echo "$(dirname "$skills_base")/commands"
      fi
      ;;
    "Claude Code")
      if [ -n "$CLAUDE_COMMANDS_ROOT" ]; then
        echo "$CLAUDE_COMMANDS_ROOT"
      else
        echo "$(dirname "$skills_base")/commands"
      fi
      ;;
    *)
      echo "$(dirname "$skills_base")/commands"
      ;;
  esac
}

install_commands_for() {
  local skills_base="$1"
  local label="$2"
  [ "$USE_COMMANDS" -eq 1 ] || return 0
  [ -d "$COMMANDS_SRC" ] || return 0
  local cmd_dir
  cmd_dir="$(resolve_command_dir_for "$skills_base" "$label")"
  mkdir -p "$cmd_dir"
  local f
  for f in cowboy.md cowboy-save.md; do
    [ -f "$COMMANDS_SRC/$f" ] && cp "$COMMANDS_SRC/$f" "$cmd_dir/$f"
  done
  echo "[prompt-cowboy] Installed slash commands ($label) -> $cmd_dir"
}

uninstall_commands_for() {
  local skills_base="$1"
  local label="$2"
  [ "$USE_COMMANDS" -eq 1 ] || return 0
  local cmd_dir
  cmd_dir="$(resolve_command_dir_for "$skills_base" "$label")"
  rm -f "$cmd_dir/cowboy.md" "$cmd_dir/cowboy-save.md"
}

install_target() {
  local skills_base="$1"
  local label="$2"
  local dst="$skills_base/$SKILL_NAME"
  mkdir -p "$skills_base"

  local warn_copy_to_link=0
  if [ "$USE_LINK" -eq 1 ] && [ -d "$dst" ] && [ ! -L "$dst" ]; then
    has_local_copy_data "$dst" && warn_copy_to_link=1
  fi

  local preserve_root=""
  if [ "$USE_LINK" -eq 0 ] && [ -d "$dst" ] && [ ! -L "$dst" ]; then
    local has_learned=0
    local has_local_profile=0
    local has_tpls=0
    [ ! -L "$dst/memory" ] && [ ! -L "$dst/memory/learned.json" ] && [ -f "$dst/memory/learned.json" ] && has_learned=1
    [ ! -L "$dst/memory" ] && [ ! -L "$dst/memory/user-profile.local.json" ] && [ -f "$dst/memory/user-profile.local.json" ] && has_local_profile=1
    [ ! -L "$dst/library" ] && [ ! -L "$dst/library/user-templates" ] && [ -d "$dst/library/user-templates" ] && has_tpls=1
    if [ "$has_learned" -eq 1 ] || [ "$has_local_profile" -eq 1 ] || [ "$has_tpls" -eq 1 ]; then
      preserve_root="$(mktemp -d)"
      TEMP_PRESERVE_DIRS+=("$preserve_root")
      if [ "$has_learned" -eq 1 ]; then
        cp "$dst/memory/learned.json" "$preserve_root/learned.json"
      fi
      if [ "$has_local_profile" -eq 1 ]; then
        cp "$dst/memory/user-profile.local.json" "$preserve_root/user-profile.local.json"
      fi
      if [ "$has_tpls" -eq 1 ]; then
        copy_real_tree_safe "$dst/library/user-templates" "$preserve_root/user-templates" ".gitkeep"
      fi
    fi
  fi

  backup_and_remove "$dst" "$skills_base"

  if [ "$warn_copy_to_link" -eq 1 ] && [ -n "$LAST_BACKUP_DIR" ]; then
    echo "[prompt-cowboy] Warning: Local Copy data backed up to $LAST_BACKUP_DIR (only 2 backups retained; migrate manually before 2 future reinstalls)." >&2
  fi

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
          if [ ! -L "$dst/$base" ]; then
            remove_tree_safe "$dst"
            echo "Error: POSIX symlink creation failed for $dst/$base (silent copy prevented). Use install.ps1 on Windows or pass --copy." >&2
            exit 1
          fi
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
  if [ -f "$CLI_SRC" ]; then
    cp "$CLI_SRC" "$dst/scripts/cowboy.py"
    chmod +x "$dst/scripts/cowboy.py"
  fi

  if [ -n "$preserve_root" ] && [ -d "$preserve_root" ]; then
    if [ -f "$preserve_root/learned.json" ]; then
      mkdir -p "$dst/memory"
      cp "$preserve_root/learned.json" "$dst/memory/learned.json"
    fi
    if [ -f "$preserve_root/user-profile.local.json" ]; then
      mkdir -p "$dst/memory"
      cp "$preserve_root/user-profile.local.json" "$dst/memory/user-profile.local.json"
    fi
    if [ -d "$preserve_root/user-templates" ]; then
      mkdir -p "$dst/library/user-templates"
      copy_real_tree_safe "$preserve_root/user-templates" "$dst/library/user-templates"
    fi
    rm -rf "$preserve_root"
  fi

  install_commands_for "$skills_base" "$label"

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
  uninstall_commands_for "$skills_base" "$label"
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

if [ "$DO_AGY" -eq 1 ]; then
  run_for "$ANTIGRAVITY_ROOT" "Antigravity"
fi
if [ "$DO_OC" -eq 1 ]; then
  run_for "$OPENCODE_ROOT" "OpenCode"
fi
if [ "$DO_CLAUDE" -eq 1 ]; then
  run_for "$CLAUDE_ROOT" "Claude Code"
fi
