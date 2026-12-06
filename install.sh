#!/usr/bin/env sh
# Copy the sms-10dlc skill into the user's Claude Code skills folder.
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)/skills/sms-10dlc"
DEST="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/sms-10dlc"
if [ -e "$DEST" ]; then
  echo "Updating existing skill at $DEST"
  rm -rf "$DEST"
fi
mkdir -p "$(dirname "$DEST")"
cp -R "$SRC" "$DEST"
echo "Installed sms-10dlc to $DEST. Restart Claude Code to load it."
