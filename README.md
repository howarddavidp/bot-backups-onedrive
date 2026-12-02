# Bot Backups (OneDrive)

Weekly per-bot Grok Bot backups into Microsoft OneDrive: one folder per bot, secrets excluded, only changed bots uploaded, quiet when nothing is new.

> **Free community plugin ($0).** Open source under the MIT License. No accounts, keys, folder IDs,
> addresses, or other personal data are included in this repository -- you supply your own destination.

Credit: Bot Backups workflow by David Howard (Dave'O).

## What you get

- `skills/bot-backups-onedrive/SKILL.md` -- the agent workflow: guided setup (one question at a time), weekly run, verification, restore.
- `scripts/build_zips.py`, `scripts/verify_zips.py` -- zip builder and secret-name verifier (standard library only).
- `scripts/upload_rclone.sh` -- optional rclone-based upload (you configure your own rclone remote).

## Install

Add this repository as a plugin in Grok Bot (or any client that loads `.cursor-plugin/plugin.json` plugins),
then tell your bot: *"Set up Bot Backups (OneDrive)."* It will ask where backups should go and when to run, and it will not
build or upload anything until you say to begin.

## How it works

1. `scripts/build_zips.py` zips each bot's portable files into `<Bot>.zip` (`<agent-id>/...` inside),
   leaving out secret-looking files and folders, skipping empty stubs and unchanged bots, and splitting archives over 100 MB.
2. `scripts/verify_zips.py` double-checks no secret-looking names slipped in.
3. Upload `upload/` to OneDrive with the connected connector's upload tool or the optional `scripts/upload_rclone.sh`.
4. The agent compares remote names/sizes and stays quiet unless something uploaded or it hit a problem.

Run locally to preview: `python3 scripts/build_zips.py --dry-run` (needs Python 3.8+; no third-party packages).
Defaults: agents under `~/agent-data/agents`, output in `~/bot-backups-staging`
(override with `--agents-dir`, `--out-dir`, or `BOT_BACKUPS_AGENTS_DIR` / `BOT_BACKUPS_OUT_DIR`).

## Safety notes

- Exclusion is by file/folder **name**. Secrets pasted into chats can still be inside conversation databases;
  use `--skip-db` to leave conversation history out.
- Keep real secrets in a password manager (a `bk-` item-name prefix is a handy convention).
- Review your destination's sharing settings: backups should stay private.
- The upload helpers in `scripts/` are optional and are provided as-is; test with `--dry-run` first.

## License

MIT -- see [LICENSE](LICENSE). Copyright (c) 2026 David Howard.
