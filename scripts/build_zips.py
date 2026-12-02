#!/usr/bin/env python3
"""Build per-bot backup zips from a Grok Bot shared computer.  MIT License.

Credit: Bot Backups workflow by David Howard (Dave'O).

For every bot folder under the agents directory this script:
  * zips the bot's portable files (profile, settings, conversation store, assets,
    attachments, other non-secret folders),
  * leaves out anything that looks like a secret (see EXCLUDED_* below),
  * skips empty stub bots,
  * skips bots whose content did not change since the previous run,
  * splits any archive larger than --max-mb into numbered parts.

Output layout (under --out-dir):
  stage/<Bot>.zip              full zip of every bot (working copy)
  upload/<Bot>/<Bot>.zip       only changed bots, ready to upload
  upload/<Bot>/<Bot>_<date>.zip.partN + REASSEMBLE.txt   when over the size cap
  manifest.json                what was built / unchanged / skipped
  state.json                   content signatures used to detect changes
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

CREDIT = "Bot Backups workflow by David Howard (Dave'O)."

EXCLUDED_DIRS = {
    "secrets", ".secrets", ".ssh", "ssh", "keys", "vault",
    "credentials", "tokens", "__pycache__",
}
EXCLUDED_FILE_RE = re.compile(
    r"(\.pem$|\.key$|\.p12$|\.pfx$|\.env($|\.)|credential|token|secret|password|"
    r"api[_-]?key|(^|/)id_(rsa|dsa|ecdsa|ed25519)$)",
    re.I,
)
DB_NAMES = ("store.db", "store.db-wal", "store.db-shm")
MEANINGFUL = {"profile.json", "settings.json", "store.db", "group.json"}


def sanitize(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "-", name).strip()
    return name or "unnamed"


def bot_name(agent_dir: Path) -> str:
    for cand in ("profile.json", "settings.json"):
        fp = agent_dir / cand
        if fp.is_file():
            try:
                data = json.loads(fp.read_text())
            except Exception:
                continue
            if isinstance(data, dict):
                n = data.get("name") or data.get("displayName") or data.get("title")
                if n:
                    return str(n)
    return agent_dir.name


def excluded(rel: str, skip_db: bool) -> bool:
    parts = Path(rel).parts
    if any(p.lower() in EXCLUDED_DIRS for p in parts):
        return True
    if EXCLUDED_FILE_RE.search(rel):
        return True
    if skip_db and parts and parts[-1] in DB_NAMES:
        return True
    return False


def iter_files(root: Path, skip_db: bool):
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        dirnames[:] = [
            d for d in dirnames
            if not excluded(d if rel_dir == "." else os.path.join(rel_dir, d), skip_db)
        ]
        for fn in filenames:
            rel = fn if rel_dir == "." else os.path.join(rel_dir, fn)
            if excluded(rel, skip_db):
                continue
            p = Path(dirpath) / fn
            if p.is_file() and not p.is_symlink():
                yield p, rel.replace("\\", "/")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def content_signature(zpath: Path) -> str:
    """Hash of (path, size, crc) for every entry except the README stamp."""
    items = []
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            if info.filename.endswith("BACKUP_README.txt"):
                continue
            items.append((info.filename, info.file_size, info.CRC))
    return hashlib.sha256(json.dumps(sorted(items)).encode()).hexdigest()


def split_file(src: Path, dest_dir: Path, base: str, chunk: int):
    parts = []
    with open(src, "rb") as inf:
        idx = 1
        while True:
            data = inf.read(chunk)
            if not data:
                break
            part = dest_dir / f"{base}.part{idx}"
            part.write_bytes(data)
            parts.append(part)
            idx += 1
    note = dest_dir / "REASSEMBLE.txt"
    note.write_text(
        CREDIT + "\n"
        f"Reassemble with:  cat {' '.join(p.name for p in parts)} > {base}\n"
        "Then unzip the result.\n"
    )
    return parts + [note]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--agents-dir", default=os.environ.get(
        "BOT_BACKUPS_AGENTS_DIR", str(Path.home() / "agent-data" / "agents")))
    ap.add_argument("--out-dir", default=os.environ.get(
        "BOT_BACKUPS_OUT_DIR", str(Path.home() / "bot-backups-staging")))
    ap.add_argument("--max-mb", type=float, default=100.0,
                    help="split archives larger than this (default 100)")
    ap.add_argument("--skip-db", action="store_true",
                    help="leave out conversation databases (store.db*)")
    ap.add_argument("--force", action="store_true",
                    help="treat every bot as changed")
    ap.add_argument("--dry-run", action="store_true",
                    help="list what would be built; write nothing")
    args = ap.parse_args()

    agents = Path(args.agents_dir)
    out = Path(args.out_dir)
    if not agents.is_dir():
        print(f"agents dir not found: {agents}", file=sys.stderr)
        return 2
    max_bytes = int(args.max_mb * 1024 * 1024)
    split_chunk = int(max_bytes * 0.9) or 1
    today = datetime.date.today().isoformat()

    state_path = out / "state.json"
    state = {}
    if state_path.is_file():
        try:
            state = json.loads(state_path.read_text())
        except Exception:
            state = {}

    if not args.dry_run:
        (out / "stage").mkdir(parents=True, exist_ok=True)
        if (out / "upload").exists():
            shutil.rmtree(out / "upload")
        (out / "upload").mkdir(parents=True)

    built, unchanged, skipped = [], [], []
    for root in sorted(p for p in agents.iterdir() if p.is_dir()):
        agent_id = root.name
        name = bot_name(root)
        slug = sanitize(name)
        files = list(iter_files(root, args.skip_db))
        if not ({rel.split("/")[-1] for _, rel in files} & MEANINGFUL):
            skipped.append({"name": name, "reason": "empty stub"})
            print(f"SKIP   {name} (empty stub)")
            continue
        if args.dry_run:
            print(f"WOULD  {name}: {len(files)} files")
            continue

        zip_path = out / "stage" / f"{slug}.zip"
        tmp = zip_path.with_suffix(".zip.tmp")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
            for src, rel in files:
                z.write(src, arcname=f"{agent_id}/{rel}")
            z.writestr(
                f"{agent_id}/BACKUP_README.txt",
                f"{CREDIT}\nBot: {name}\nAgent id: {agent_id}\n"
                f"Built: {datetime.datetime.now().astimezone().isoformat()}\n"
                "Secrets excluded (by file/folder name). Conversation databases may "
                "still contain secrets that were pasted into chats.\n",
            )
        os.replace(tmp, zip_path)

        sig = content_signature(zip_path)
        same = (not args.force) and state.get(slug) == sig
        rec = {"name": name, "slug": slug, "agent_id": agent_id,
               "size": zip_path.stat().st_size, "sha256": sha256(zip_path),
               "files": len(files), "changed": not same, "artifacts": []}
        if same:
            unchanged.append(rec)
            print(f"SAME   {name}")
            continue

        dest = out / "upload" / slug
        dest.mkdir(parents=True, exist_ok=True)
        if rec["size"] > max_bytes:
            base = f"{slug}_{today}.zip"
            tmp_full = dest / base
            shutil.copy2(zip_path, tmp_full)
            arts = split_file(tmp_full, dest, base, split_chunk)
            tmp_full.unlink()
            print(f"SPLIT  {name}: {len(arts) - 1} parts")
        else:
            shutil.copy2(zip_path, dest / f"{slug}.zip")
            arts = [dest / f"{slug}.zip"]
            print(f"BUILT  {name}: {rec['size']} bytes")
        rec["artifacts"] = [str(a.relative_to(out)) for a in arts]
        state[slug] = sig
        built.append(rec)

    if not args.dry_run:
        state_path.write_text(json.dumps(state, indent=2))
        (out / "manifest.json").write_text(json.dumps({
            "credit": CREDIT, "date": today,
            "built": built, "unchanged": unchanged, "skipped": skipped,
        }, indent=2))
    print(f"built={len(built)} unchanged={len(unchanged)} skipped={len(skipped)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
