#!/usr/bin/env bash
set -euo pipefail

# Install VRChat Avatar Modding Skills on macOS / Linux.
# Usage: ./install.sh [codex|antigravity|cursor|all] [--force]

CLIENT="${1:-codex}"
FORCE=0

shift || true
for arg in "$@"; do
  case "$arg" in
    --force) FORCE=1 ;;
    *) echo "Unknown option: $arg" >&2; exit 1 ;;
  esac
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_SRC="$ROOT/skills"

install_to() {
  local name="$1"
  local dest_root="$2"
  mkdir -p "$dest_root"
  echo ""
  echo "[$name] Installing skills to: $dest_root"
  for skill_dir in "$SKILLS_SRC"/*/; do
    skill_name="$(basename "$skill_dir")"
    dest="$dest_root/$skill_name"
    legacy=""
    case "$skill_name" in
      vrchat-avatar-modding) legacy=vrchat-avatar-modding-skill ;;
      vrchat-project-audit-and-repair) legacy=vrchat-avatar-polish-and-repair ;;
      read-vrc-unity-project) legacy=VRChatEditorSkill ;;
      vrchat-clothing-rebuild) ;;
      *) continue ;;
    esac
    if [ -e "$dest" ] || { [ -n "$legacy" ] && [ -e "$dest_root/$legacy" ]; }; then
      if [ "$FORCE" -ne 1 ]; then
        echo "  Skipped '$skill_name' (already exists). Re-run with --force to migrate."
        continue
      fi
      mkdir -p "$dest_root/../skill-backups"
      backup="$(mktemp -d "$dest_root/../skill-backups/update.XXXXXXXX")"
      for entry in "$skill_name" "$legacy"; do
        [ -n "$entry" ] && [ -e "$dest_root/$entry" ] || continue
        [ -f "$dest_root/$entry/SKILL.md" ] && [ ! -L "$dest_root/$entry" ] || exit 1
        mv "$dest_root/$entry" "$backup/"
      done
      echo "  Backup: $backup"
    fi
    cp -R "${skill_dir%/}" "$dest"
    echo "  Installed: $skill_name"
  done
}

case "$CLIENT" in
  codex)       install_to "codex"       "$HOME/.codex/skills" ;;
  antigravity) install_to "antigravity" "$HOME/.gemini/config/skills" ;;
  cursor)      install_to "cursor"      "$HOME/.cursor/skills" ;;
  all)
    install_to "codex"       "$HOME/.codex/skills"
    install_to "antigravity" "$HOME/.gemini/config/skills"
    install_to "cursor"      "$HOME/.cursor/skills"
    ;;
  *)
    echo "Usage: $0 [codex|antigravity|cursor|all] [--force]" >&2
    exit 1
    ;;
esac

echo ""
echo "Done! Restart your AI client or open a new session to load the skills."
