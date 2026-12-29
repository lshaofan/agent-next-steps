#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_HARNESS="antigravity"
HARNESS_SET=""
MODE="copy"
FORCE=0

usage() {
  cat <<'EOF'
Usage: ./install.sh [harness] [--link] [--force]

Harnesses:
  antigravity   Install the Google Antigravity plugin (default)
  codex         Install or refresh the local Codex plugin via the Codex CLI
  pi-roam       Install the native Pi Roam plugin into ~/.config/pi/plugins/next-steps

Options:
  --link        Antigravity & Pi Roam. Symlink instead of copying (recommended for git pull updates)
  --force       Antigravity & Pi Roam. Overwrite an existing installation
  -h, --help    Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    antigravity|codex|pi-roam)
      if [[ -n "${HARNESS_SET:-}" ]]; then
        echo "Specify only one harness." >&2
        exit 1
      fi
      HARNESS_SET=1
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
  codex)
    if [[ "$MODE" != copy || "$FORCE" -ne 0 ]]; then
      echo "Codex manages its own cache. Use ./install.sh codex without --link or --force." >&2
      exit 1
    fi
    command -v codex >/dev/null || { echo "Install the Codex CLI first." >&2; exit 1; }
    python3 -c 'import fcntl, sqlite3, sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || {
      echo "Codex Next Steps requires Python 3.9+ with fcntl and sqlite3 on macOS or Linux." >&2
      exit 1
    }
    codex plugin marketplace add "$SCRIPT_DIR"
    codex plugin add next-steps@agent-next-steps
    echo "Start a new conversation and review the Next Steps hook in Settings > Hooks or /hooks."
    exit 0
    ;;
  antigravity)
    SRC_DIR="$SCRIPT_DIR/harnesses/antigravity"
    PLUGINS_DIR="${ANTIGRAVITY_PLUGINS_DIR:-$HOME/.gemini/config/plugins}"
    DEST_DIR="$PLUGINS_DIR/next-steps"
    DONE_MESSAGE="Done. Antigravity picks up the plugin automatically on your next conversation turn."
    ;;
  pi-roam)
    SRC_DIR="$SCRIPT_DIR/harnesses/pi-roam"
    PLUGINS_DIR="${PI_ROAM_PLUGINS_DIR:-$HOME/.config/pi/plugins}"
    DEST_DIR="$PLUGINS_DIR/next-steps"
    DONE_MESSAGE="Done. Open Pi Roam > Plugins and click Apply (or run 'pi-roam apply') to load Next Steps."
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

echo "$DONE_MESSAGE"
