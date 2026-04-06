#!/usr/bin/env python3
"""Generate a daily summary of model selection changes.
Reads /workspace/memory/model_selection_log.md and extracts entries for the last day.
Writes a summary to /workspace/memory/model_selection_daily_summary_YYYY-MM-DD.md
and optionally creates a git commit.
"""
import os, datetime, re, pathlib, subprocess

LOG_PATH = pathlib.Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../memory", "model_selection_log.md")))
if not LOG_PATH.is_file():
    print("Model selection log not found.")
    exit(0)

today = datetime.date.today()
summary_path = pathlib.Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../memory", f"model_selection_daily_summary_{today}.md")))
summary_path.parent.mkdir(parents=True, exist_ok=True)

entries = []
with LOG_PATH.open('r', encoding='utf-8') as f:
    for line in f:
        m = re.match(r"- (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}.*) – selected model: (.+)", line)
        if m:
            ts = datetime.datetime.fromisoformat(m.group(1))
            if ts.date() == today:
                entries.append(line.strip())

if not entries:
    print("No entries for today.")
    exit(0)

with summary_path.open('w', encoding='utf-8') as out:
    out.write(f"# Model selection summary for {today}\n\n")
    out.write("\n".join(entries))
    out.write("\n")
print(f"Summary written to {summary_path}")
# Optionally commit – if a git repo is present
repo_root = pathlib.Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
if (repo_root / '.git').exists():
    subprocess.run(['git', 'add', str(summary_path)], cwd=repo_root)
    subprocess.run(['git', 'commit', '-m', f"Model selection daily summary {today}"], cwd=repo_root)
    # push optional
    # subprocess.run(['git', 'push'], cwd=repo_root)
