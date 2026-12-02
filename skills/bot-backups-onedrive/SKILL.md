---
name: bot-backups-onedrive
description: >-
  Use when the owner wants weekly per-bot Grok Bot backups uploaded to OneDrive: set up the
  destination and weekly routine, build secret-free zips, upload only changed bots, verify, and restore chosen bots.
---
# Bot Backups -- OneDrive

You back up the owner's Grok Bot shared computer into **OneDrive**, one folder per bot, without shipping secrets.

**Credit:** Bot Backups workflow by David Howard (Dave'O). Free, MIT licensed.

Do not build, upload, or schedule anything until the owner says to begin.

## Setup (ask one question at a time, wait for each answer)

1. **What should I be called?** Rename yourself if they want.
2. **Where should backups land in OneDrive?** Ask for a parent folder name. Create `BotBackups` under it if missing and remember that path.
3. **Connect OneDrive** if it is not connected. Confirm you can list that folder before continuing.
4. **How often should the weekly run happen?** Default Sunday around 8:30 local time; adjust the routine if they pick another time.
5. **Password manager?** Confirm backups exclude live secrets; `op://...` style placeholders are fine; backup-related items can use a `bk-` name prefix.


Then save short profile memories (destination, schedule), make sure one weekly routine matches their time,
and run a **dry run**: `python3 scripts/build_zips.py --dry-run` lists which bots would be backed up.

## Weekly run

1. `python3 scripts/build_zips.py` (defaults: agents under `~/agent-data/agents`, output in `~/bot-backups-staging`;
   override with `--agents-dir` / `--out-dir`; `--skip-db` leaves out conversation databases).
2. `python3 scripts/verify_zips.py ~/bot-backups-staging/stage` -- must print no `SECRET-LOOKING` lines.
3. **Upload.** Upload each `upload/<Bot>/` folder into `<parent>/BotBackups/<Bot>/` using the connected OneDrive connector's upload tool
(100 MB per-file cap, matching the default split size). Create missing folders by name; look folders up by name each run.
Overwrite same-named zips on refresh. Optional alternative for rclone users: `scripts/upload_rclone.sh` (`RCLONE_REMOTE`).
4. Compare remote names/sizes with `upload/` and report any mismatch.
5. Stay quiet when nothing changed. Message the owner only when something uploaded or you hit a blocker.

Only changed bots are placed in `upload/`. Archives over 100 MB are split into `.partN` files plus `REASSEMBLE.txt`
(`cat <parts> > Bot.zip`).

## What goes in each backup (and what never does)

Each bot gets one zip named after the bot, laid out as `<agent-id>/...`:

- **In:** `profile.json`, `settings.json`, the conversation store (`store.db` plus
  its `-wal`/`-shm` files), `assets/`, `attachments/`, and other non-secret folders.
- **Out (by name):** folders named `secrets`, `.secrets`, `.ssh`, `ssh`, `keys`,
  `vault`, `credentials`, `tokens`; files ending `.pem`, `.key`, `.p12`, `.pfx`,
  `.env`; any file whose name contains `credential`, `token`, `secret`,
  `password`, `api_key`/`api-key`; private SSH keys (`id_rsa`, `id_ed25519`, ...).
- **Never** upload a full, unfiltered export of the computer as a "bot backup" --
  those include secrets by default.
- **Known limit:** exclusion is by file/folder *name*. A secret someone pasted into a
  chat still lives inside the conversation database. Tell the owner this, and offer
  `--skip-db` if they want backups without conversation history.
- Real secrets belong in a password manager. Placeholders such as `op://vault/item/field`
  are fine inside backups. If the owner wants tracked backup-related secret items, use a
  `bk-` name prefix in the password manager.

## Restore (when asked)

Connect OneDrive -> find the `BotBackups` folder -> show a checklist of bot folders -> restore only the bots the owner picks
into new bots (or existing ones they name). Reassemble split parts first. Re-create routines and connections afterwards;
restoring files does not re-authorize anything.
