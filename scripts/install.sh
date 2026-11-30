#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SKILL_NAME="prompt-cowboy"
SKILL_SRC="$REPO_ROOT/skills/$SKILL_NAME"
CATALOG_SRC="$REPO_ROOT/data/catalog.json"
CLI_SRC="$REPO_ROOT/scripts/cowboy.py"

ANTIGRAVITY_ROOT="${HOME}/.gemini/config/skills"
OPENCODE_ROOT="${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills"
CLAUDE_ROOT="${HOME}/.claude/skills"

DO_AGY=0
DO_OC=0
DO_CLAUDE=0
DO_ALL=0
DO_UNINSTALL=0

for arg in "$@"; do
  case "$arg" in
    --antigravity) DO_AGY=1 ;;
    --opencode) DO_OC=1 ;;
    --claude) DO_CLAUDE=1 ;;
    --all) DO_ALL=1 ;;
    --uninstall) DO_UNINSTALL=1 ;;
    *)
      echo "Unknown option: $arg" >&2
      echo "Usage: $0 [--antigravity] [--opencode] [--claude] [--all] [--uninstall]" >&2
      exit 1
      ;;
  esac
done

if [ "$DO_ALL" -eq 1 ]; then
  DO_AGY=1
  DO_OC=1
  DO_CLAUDE=1
elif [ "$DO_AGY" -eq 0 ] && [ "$DO_OC" -eq 0 ] && [ "$DO_CLAUDE" -eq 0 ]; then
  DO_AGY=1
fi

backup_and_remove() {
  local dst="$1"
  local skills_base="$2"
  if [ -e "$dst" ]; then
    local backup_root="$skills_base/.backups"
    mkdir -p "$backup_root"
    local ts
    ts="$(date +%Y%m%d_%H%M%S)"
    local bak="$backup_root/${SKILL_NAME}_${ts}"
    cp -R "$dst" "$bak"
    echo "[prompt-cowboy] Backed up existing install to: $bak"
    rm -rf "$dst"
  fi
}

install_target() {
  local skills_base="$1"
  local label="$2"
  local dst="$skills_base/$SKILL_NAME"
  mkdir -p "$skills_base"
  backup_and_remove "$dst" "$skills_base"
  cp -R "$SKILL_SRC" "$dst"
  mkdir -p "$dst/data" "$dst/scripts"
  [ -f "$CATALOG_SRC" ] && cp "$CATALOG_SRC" "$dst/data/catalog.json"
  [ -f "$CLI_SRC" ] && cp "$CLI_SRC" "$dst/scripts/cowboy.py"
  echo "[prompt-cowboy] Installed ($label) -> $dst"
}

uninstall_target() {
  local skills_base="$1"
  local label="$2"
  local dst="$skills_base/$SKILL_NAME"
  if [ -e "$dst" ]; then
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
