#!/usr/bin/env python3
"""Project 10: Build GitHub-ready release zip (/workspace/n8n-cicd-notifier.zip) excluding secrets and .git."""

import os
import subprocess
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_ZIP = "/workspace/n8n-cicd-notifier.zip"

tracked = subprocess.check_output(["git", "-C", ROOT, "ls-files"], text=True).splitlines()
# Include untracked non-secret files only if explicitly tracked; git ls-files guarantees .env is never included
count = 0
with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for rel in sorted(tracked):
        if rel == ".env" or rel.startswith("workflows/.generated/"):
            continue
        full = os.path.join(ROOT, rel)
        if os.path.isfile(full):
            zf.write(full, arcname=os.path.join("n8n-cicd-notifier", rel))
            count += 1

print(f"Built {OUT_ZIP}: {count} files, {os.path.getsize(OUT_ZIP)} bytes")
