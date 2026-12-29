#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_HARNESS="antigravity"
MODE="copy"
FORCE=0

usage() {
  cat <<'EOF'
Usage: ./install.sh [harness] [--link] [--force]

Harnesses:
  antigravity   Install the Google Antigravity plugin (default)

Options:
  --link        Symlink instead of copying (recommended for git pull updates)
  --force       Overwrite an existing installation
  -h, --help    Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    antigravity)
      TARGET_HARNESS="$1"
      shift
      ;;
    --link)
      MODE="link"
      shift
      ;;
    --force)
      FORCE=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unsupported harness or option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

case "$TARGET_HARNESS" in
  antigravity)
    SRC_DIR="$SCRIPT_DIR/harnesses/antigravity"
    PLUGINS_DIR="${ANTIGRAVITY_PLUGINS_DIR:-$HOME/.gemini/config/plugins}"
    DEST_DIR="$PLUGINS_DIR/next-steps"
    ;;
  *)
    echo "Harness '$TARGET_HARNESS' is not implemented yet." >&2
    exit 1
    ;;
esac

if [[ ! -d "$SRC_DIR" ]]; then
  echo "Source directory not found: $SRC_DIR" >&2
  exit 1
fi

mkdir -p "$PLUGINS_DIR"

if [[ -e "$DEST_DIR" || -L "$DEST_DIR" ]]; then
  if [[ "$FORCE" -ne 1 ]]; then
    echo "Destination already exists: $DEST_DIR" >&2
    echo "Re-run with --force to replace it." >&2
    exit 1
  fi
  rm -rf "$DEST_DIR"
fi

if [[ "$MODE" == "link" ]]; then
  ln -s "$SRC_DIR" "$DEST_DIR"
  echo "Linked $SRC_DIR -> $DEST_DIR"
else
  cp -R "$SRC_DIR" "$DEST_DIR"
  echo "Installed $TARGET_HARNESS plugin to $DEST_DIR"
fi

echo "Done. Antigravity picks up the plugin automatically on your next conversation turn."
