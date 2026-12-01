#!/usr/bin/env python3
"""Site safety checks, run on every push (see .github/workflows/site-checks.yml).

1. No duplicate files: two tracked files with identical bytes fail the check.
2. No broken references: every local file that a page or stylesheet points to
   (src, href, srcset, CSS url()) must exist.

Run locally with:  python3 scripts/check_site.py
"""
import hashlib, os, re, subprocess, sys
from urllib.parse import unquote, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True,
                       text=True, check=True).stdout.split("\n")
files = [f for f in files if f and os.path.isfile(os.path.join(ROOT, f))]
errors = []

# 1. duplicates
by_hash = {}
for f in files:
    with open(os.path.join(ROOT, f), "rb") as fh:
        by_hash.setdefault(hashlib.sha256(fh.read()).hexdigest(), []).append(f)
for group in by_hash.values():
    if len(group) > 1:
        errors.append("Duplicate files (identical contents): " + ", ".join(sorted(group)))

# 2. broken references
ATTR = re.compile(r"""\b(?:src|href)\s*=\s*["']([^"']+)["']""", re.I)
SRCSET = re.compile(r"""\bsrcset\s*=\s*["']([^"']+)["']""", re.I)
CSSURL = re.compile(r"""url\(\s*["']?([^"')]+)["']?\s*\)""", re.I)
for f in files:
    if not f.endswith((".html", ".css")):
        continue
    text = open(os.path.join(ROOT, f), encoding="utf-8").read()
    refs = ATTR.findall(text) + CSSURL.findall(text)
    for s in SRCSET.findall(text):
        refs += [part.strip().split()[0] for part in s.split(",") if part.strip()]
    for ref in refs:
        u = urlparse(ref)
        if u.scheme or u.netloc or ref.startswith(("#", "data:", "mailto:", "tel:")):
            continue
        path = unquote(u.path)
        if not path:
            continue
        base = ROOT if path.startswith("/") else os.path.join(ROOT, os.path.dirname(f))
        target = os.path.normpath(os.path.join(base, path.lstrip("/")))
        if os.path.isdir(target):
            target = os.path.join(target, "index.html")
        if not os.path.exists(target):
            errors.append(f"{f}: references missing file '{ref}'")

if errors:
    print("Site check FAILED:\n  " + "\n  ".join(sorted(set(errors))))
    sys.exit(1)
print(f"Site check passed: {len(files)} files, no duplicates, no missing references.")
