#!/usr/bin/env python3
"""Project 10: Scan git repo tracked files and release zip for leaked secrets (must return 0 hits)."""

import os
import re
import subprocess
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIP_PATH = "/workspace/n8n-cicd-notifier.zip"

# Load actual live secrets from .env so we catch any accidental literal leak
live_secrets = []
env_path = os.path.join(ROOT, ".env")
if os.path.exists(env_path):
    for line in open(env_path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            if any(w in k for w in ("PASSWORD", "SECRET", "TOKEN", "KEY")) and len(v) >= 16 and not v.startswith("CHANGE_ME"):
                live_secrets.append((k, v))

PATTERNS = [
    ("github_pat", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("gitlab_pat", re.compile(r"glpat-[A-Za-z0-9_-]{16,}")),
    ("slack_token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{16,}")),
    ("slack_webhook", re.compile(r"https://hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]+")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("google_key", re.compile(r"AIzaSy[A-Za-z0-9_-]{30,}")),
]

TEXT_EXTS = {".py", ".sh", ".ps1", ".sql", ".json", ".yml", ".yaml", ".md", ".txt", ".example", ".svg", ".gitignore", ".gitattributes"}

def scan_bytes(name: str, data: bytes):
    hits = []
    try:
        txt = data.decode("utf-8")
    except UnicodeDecodeError:
        return hits
    for k, v in live_secrets:
        if v in txt:
            hits.append(f"{name}: leaked live .env secret {k}")
    for pname, rx in PATTERNS:
        if rx.search(txt):
            hits.append(f"{name}: matched pattern {pname}")
    return hits

# 1. Scan tracked repo files
repo_hits = []
tracked = subprocess.check_output(["git", "-C", ROOT, "ls-files"], text=True).splitlines()
repo_scanned = 0
for rel in tracked:
    if rel == "scripts/scan-secrets.py":
        continue
    ext = os.path.splitext(rel)[1].lower()
    if ext not in TEXT_EXTS and os.path.basename(rel) not in ("LICENSE", "VERSION", ".gitignore", ".gitattributes", ".env.example"):
        continue
    full = os.path.join(ROOT, rel)
    if os.path.isfile(full):
        repo_scanned += 1
        repo_hits.extend(scan_bytes(rel, open(full, "rb").read()))

with open(os.path.join(ROOT, "test-evidence/secret-scan-repo.txt"), "w", encoding="utf-8") as f:
    f.write(f"Scanned {repo_scanned} tracked text files in repo.\n")
    f.write(f"Live .env secrets checked: {len(live_secrets)}\n")
    f.write(f"Hits: {len(repo_hits)}\n")
    for h in repo_hits:
        f.write(f"  HIT: {h}\n")

# 2. Scan release zip
zip_hits = []
zip_scanned = 0
if os.path.exists(ZIP_PATH):
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        for info in zf.infolist():
            if info.is_dir() or info.filename.endswith("scripts/scan-secrets.py"):
                continue
            if os.path.basename(info.filename) == ".env":
                zip_hits.append(f"{info.filename}: .env included in zip!")
                continue
            ext = os.path.splitext(info.filename)[1].lower()
            if ext not in TEXT_EXTS and os.path.basename(info.filename) not in ("LICENSE", "VERSION", ".gitignore", ".gitattributes", ".env.example"):
                continue
            zip_scanned += 1
            zip_hits.extend(scan_bytes(info.filename, zf.read(info.filename)))

with open(os.path.join(ROOT, "test-evidence/secret-scan-zip.txt"), "w", encoding="utf-8") as f:
    f.write(f"Scanned {zip_scanned} text files in {ZIP_PATH}.\n")
    f.write(f"Live .env secrets checked: {len(live_secrets)}\n")
    f.write(f"Hits: {len(zip_hits)}\n")
    for h in zip_hits:
        f.write(f"  HIT: {h}\n")

print(f"Repo scan: {repo_scanned} files, {len(repo_hits)} hits")
print(f"Zip scan:  {zip_scanned} files, {len(zip_hits)} hits")
assert len(repo_hits) == 0 and len(zip_hits) == 0, (repo_hits, zip_hits)
