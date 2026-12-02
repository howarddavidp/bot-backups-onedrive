#!/usr/bin/env bash
# Optional helper: upload staged backups with rclone.  MIT License.
# Credit: Bot Backups workflow by David Howard (Dave'O).
#
# Usage:  RCLONE_REMOTE=<your-remote-name> [DEST=BotBackups] scripts/upload_rclone.sh [--dry-run]
# You configure the rclone remote yourself ("rclone config"); no credentials live in this repo.
set -euo pipefail
: "${RCLONE_REMOTE:?set RCLONE_REMOTE to the name of your rclone remote}"
SRC="${BOT_BACKUPS_OUT_DIR:-$HOME/bot-backups-staging}/upload"
DEST="${DEST:-BotBackups}"
EXTRA=()
[[ "${1:-}" == "--dry-run" ]] && EXTRA+=(--dry-run)
command -v rclone >/dev/null || { echo "rclone is not installed" >&2; exit 2; }
[[ -d "$SRC" ]] || { echo "nothing staged at $SRC (run build_zips.py first)" >&2; exit 2; }
rclone copy "$SRC" "${RCLONE_REMOTE}:${DEST}" --checksum --progress "${EXTRA[@]}"
echo "uploaded $SRC -> ${RCLONE_REMOTE}:${DEST}"
