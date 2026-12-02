#!/usr/bin/env python3
"""Check that backup zips contain no secret-looking file names.  MIT License.

Usage: verify_zips.py [DIR]   (default: ~/bot-backups-staging/stage)
Exits 1 and lists offenders if any entry matches the exclusion rules.
Credit: Bot Backups workflow by David Howard (Dave'O).
"""
import re
import sys
import zipfile
from pathlib import Path

BAD = re.compile(
    r"(\.pem$|\.key$|\.p12$|\.pfx$|\.env($|\.)|credential|token|secret|password|"
    r"api[_-]?key|(^|/)id_(rsa|dsa|ecdsa|ed25519)$)", re.I)
BAD_DIRS = {"secrets", ".secrets", ".ssh", "ssh", "keys", "vault", "credentials", "tokens"}


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "bot-backups-staging" / "stage"
    bad, count = [], 0
    for zp in sorted(root.glob("*.zip")):
        count += 1
        with zipfile.ZipFile(zp) as z:
            for n in z.namelist():
                if BAD.search(n) or any(p.lower() in BAD_DIRS for p in Path(n).parts):
                    bad.append(f"{zp.name}: {n}")
    print(f"checked {count} zip(s)")
    for line in bad:
        print("SECRET-LOOKING:", line)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
