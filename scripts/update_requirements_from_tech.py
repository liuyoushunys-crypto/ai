#!/usr/bin/env python3
"""Integrate latest tech updates into product requirement document and create a PR.

Steps:
1. Locate the newest tech_updates_YYYY-MM-DD.md file in /workspace/memory.
2. Extract bullet items and append them under a dated section in docs/requirements.md.
3. Commit changes, push to a new branch, and open a PR via GitHub CLI (gh).
   - Assumes a remote named 'origin' exists and GitHub CLI is installed.
   - Branch name: tech-update-YYYYMMDD-HHMM
   - PR title and body include a summary of added items.
"""
import os, sys, subprocess, datetime, re

# Paths
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MEMORY_DIR = os.path.join(BASE_DIR, "memory")
DOCS_DIR = os.path.join(BASE_DIR, "docs")
REQ_PATH = os.path.join(DOCS_DIR, "requirements.md")

# Ensure docs/requirements.md exists
os.makedirs(DOCS_DIR, exist_ok=True)
if not os.path.exists(REQ_PATH):
    with open(REQ_PATH, "w", encoding="utf-8") as f:
        f.write("# Product Requirements\n\n")

# Find the latest tech_updates_*.md file
pattern = re.compile(r"tech_updates_(\d{4}-\d{2}-\d{2})\.md")
latest_file = None
latest_date = None
for fname in os.listdir(MEMORY_DIR):
    m = pattern.match(fname)
    if m:
        d = m.group(1)
        if latest_date is None or d > latest_date:
            latest_date = d
            latest_file = fname
if not latest_file:
    print("No tech update file found.")
    sys.exit(0)

update_path = os.path.join(MEMORY_DIR, latest_file)
# Read new entries (lines starting with '- [')
entries = []
with open(update_path, "r", encoding="utf-8") as f:
    for line in f:
        if line.startswith("- ["):
            entries.append(line.strip())
if not entries:
    print("No new entries to add.")
    sys.exit(0)

# Append to requirements.md under a date heading
now = datetime.datetime.now()
section_header = f"## Tech updates {now.strftime('%Y-%m-%d %H:%M')}\n"
with open(REQ_PATH, "a", encoding="utf-8") as f:
    f.write("\n" + section_header)
    for e in entries:
        f.write(e + "\n")

print(f"Appended {len(entries)} entries to {REQ_PATH}")

# Git operations
branch_name = f"tech-update-{now.strftime('%Y%m%d-%H%M') }"
subprocess.run(["git", "checkout", "-b", branch_name], cwd=BASE_DIR, check=True)
subprocess.run(["git", "add", REQ_PATH], cwd=BASE_DIR, check=True)
commit_msg = f"Update requirements with tech news from {latest_file}"
subprocess.run(["git", "commit", "-m", commit_msg], cwd=BASE_DIR, check=True)
# Push branch (assumes remote 'origin')
subprocess.run(["git", "push", "-u", "origin", branch_name], cwd=BASE_DIR, check=True)
# Create PR via GitHub CLI
pr_title = f"[Tech] Update requirements – {now.strftime('%Y-%m-%d')}"
pr_body = f"Incorporates {len(entries)} new tech items from {latest_file}.\n\nItems:\n" + "\n".join(entries)
subprocess.run(["gh", "pr", "create", "--title", pr_title, "--body", pr_body, "--head", branch_name], cwd=BASE_DIR, check=True)
print("Pull request created.")
