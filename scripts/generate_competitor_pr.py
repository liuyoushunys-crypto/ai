#!/usr/bin/env python3
"""Generate a feature‑comparison report from competitor updates and open a PR.

Workflow:
1. Locate the latest `competitor_updates_YYYY-MM-DD.md` file under /workspace/memory.
2. Parse each bullet entry – extract the title, URL and (optional) type.
3. For each entry fetch its content again:
   - If the URL is a GitHub repo, fetch the raw README (master branch).
   - Otherwise fetch the page HTML and keep the first 300 characters.
4. Build a markdown report summarising each competitor (title + short excerpt).
5. Save the report to `docs/competitor_report_YYYY-MM-DD.md`.
6. Create a new git branch, add the report, commit, push and open a PR using `hub`.

The script assumes the repository root is two levels up from this file
(`/workspace/skills/virtual_company`). It also assumes `hub` is installed
(and configured with appropriate credentials).
"""
import os, sys, re, datetime, pathlib, subprocess, urllib.request, json

# ---------- Helpers ----------
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MEMORY_DIR = REPO_ROOT / "memory"
DOCS_DIR = REPO_ROOT / "docs"

def find_latest_competitor_file():
    pattern = re.compile(r"competitor_updates_(\d{4}-\d{2}-\d{2})\.md")
    latest_date = None
    latest_path = None
    for f in MEMORY_DIR.iterdir():
        m = pattern.match(f.name)
        if m:
            d = m.group(1)
            if latest_date is None or d > latest_date:
                latest_date = d
                latest_path = f
    return latest_path, latest_date

def parse_entries(file_path):
    entries = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("- ["):
                # Format: - [Title](url)  
                # Extract title and url
                try:
                    title_part, rest = line.split('](', 1)
                    title = title_part[3:]  # after '- ['
                    url = rest.split(')')[0]
                    entries.append({"title": title.strip(), "url": url.strip()})
                except Exception:
                    continue
    return entries

def fetch_content(entry):
    url = entry["url"]
    try:
        if "github.com" in url:
            # Build raw README URL (assume master branch)
            raw = url.rstrip('/')
            raw = raw.replace('github.com', 'raw.githubusercontent.com') + '/master/README.md'
            with urllib.request.urlopen(raw, timeout=20) as resp:
                return resp.read().decode('utf-8', errors='ignore')
        else:
            with urllib.request.urlopen(url, timeout=20) as resp:
                html = resp.read().decode('utf-8', errors='ignore')
                return html
    except Exception as e:
        print(f"Error fetching {url}: {e}", file=sys.stderr)
        return None

def truncate(text, limit=300):
    if not text:
        return ""
    return text[:limit].replace('\n', ' ').strip() + ("..." if len(text) > limit else "")

def create_report(entries, date_str):
    report_path = DOCS_DIR / f"competitor_report_{date_str}.md"
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as out:
        out.write(f"# Competitor Comparison Report – {date_str}\n\n")
        for e in entries:
            content = fetch_content(e)
            snippet = truncate(content)
            out.write(f"## {e['title']}\n")
            out.write(f"*Source*: [{e['url']}]({e['url']})\n\n")
            if snippet:
                out.write(f"> {snippet}\n\n")
            else:
                out.write("(No content fetched)\n\n")
    return report_path

def git_commit_and_pr(report_path, date_str):
    branch_name = f"competitor-report-{date_str.replace('-', '')}"  # e.g. competitor-report-20230406
    # Create new branch
    subprocess.run(["git", "checkout", "-b", branch_name], cwd=REPO_ROOT, check=True)
    # Add report file
    subprocess.run(["git", "add", str(report_path)], cwd=REPO_ROOT, check=True)
    commit_msg = f"Add competitor comparison report for {date_str}"
    subprocess.run(["git", "commit", "-m", commit_msg], cwd=REPO_ROOT, check=True)
    # Push branch (assumes remote named 'origin')
    subprocess.run(["git", "push", "-u", "origin", branch_name], cwd=REPO_ROOT, check=True)
    # Open PR via hub
    pr_title = f"[Report] Competitor comparison {date_str}"
    pr_body = f"Automatically generated competitor comparison report for {date_str}."
    subprocess.run(["hub", "pull-request", "-m", pr_title, "-m", pr_body, "-b", branch_name], cwd=REPO_ROOT, check=True)

def main():
    latest_file, date_str = find_latest_competitor_file()
    if not latest_file:
        print("No competitor update file found.")
        return
    entries = parse_entries(latest_file)
    if not entries:
        print("No entries to process.")
        return
    report_path = create_report(entries, date_str)
    print(f"Report generated at {report_path}")
    git_commit_and_pr(report_path, date_str)
    print("Pull request created.")

if __name__ == "__main__":
    main()
