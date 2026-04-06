#!/usr/bin/env python3
"""Generate code improvement suggestions based on the latest tech updates.

Steps:
1. Find the most recent `tech_updates_YYYY-MM-DD.md` file in /workspace/memory.
2. Read its bullet items (title, link, date).
3. Build a prompt for the NVIDIA NIM model asking for concrete code changes
   that would incorporate the new technologies/ideas into the project.
4. Send the prompt to the NIM endpoint (uses the same API key as other scripts).
5. Write the model's response to a markdown file `docs/code_improvement_YYYY-MM-DD.md`.
6. Optionally create a PR with the new file (using `hub`).

The script is safe to run automatically – it never modifies existing source
files directly; it only creates a new report and PR for review.
"""
import os, sys, json, urllib.request, datetime, pathlib, subprocess

# Paths
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MEMORY_DIR = REPO_ROOT / "memory"
DOCS_DIR = REPO_ROOT / "docs"

# Find latest tech_updates file
tech_file = None
latest_date = None
for f in MEMORY_DIR.iterdir():
    if f.name.startswith('tech_updates_') and f.suffix == '.md':
        date_part = f.name[len('tech_updates_'):-3]
        if latest_date is None or date_part > latest_date:
            latest_date = date_part
            tech_file = f
if not tech_file:
    print('No tech update file found.', file=sys.stderr)
    sys.exit(0)

# Read bullet lines
items = []
with tech_file.open('r', encoding='utf-8') as f:
    for line in f:
        line = line.strip()
        if line.startswith('- ['):
            # format - [Title](url)  _date_
            try:
                title_part, rest = line.split('](', 1)
                title = title_part[3:]
                url = rest.split(')')[0]
                items.append(f"{title}: {url}")
            except Exception:
                continue
if not items:
    print('No items to suggest.', file=sys.stderr)
    sys.exit(0)

# Build prompt
prompt = """You are a senior Python/React developer for the Nimbus Code project.\n"""
prompt += "Given the following recent technology/news items, propose concrete code improvements, new features, or refactorings that would make the project more modern, efficient, and competitive.\n"
prompt += "Provide the suggestions as a markdown list, indicating the file(s) to modify and the exact code snippets (or pseudocode) to add.\n"
prompt += "Do not modify existing files directly; just suggest.\n"
prompt += "Tech updates:\n" + "\n".join(items) + "\n"

# Call NVIDIA NIM endpoint
API_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
TOKEN = os.getenv('NIM_API_KEY', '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')
payload = {
    "model": "nvidia/llama-3.1-nemotron-70b-instruct",
    "messages": [{"role": "user", "content": prompt}],
    "max_tokens": 1500,
    "temperature": 0.7,
}
req = urllib.request.Request(API_URL, data=json.dumps(payload).encode('utf-8'))
req.add_header('Authorization', f'Bearer {TOKEN}')
req.add_header('Content-Type', 'application/json')

try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        resp_data = json.loads(resp.read())
    suggestion = resp_data.get('choices', [{}])[0].get('message', {}).get('content', '')
except Exception as e:
    print(f'Error calling NIM: {e}', file=sys.stderr)
    sys.exit(1)

# Write suggestion to markdown
report_path = DOCS_DIR / f'code_improvement_{latest_date}.md'
DOCS_DIR.mkdir(parents=True, exist_ok=True)
with report_path.open('w', encoding='utf-8') as out:
    out.write(f'# Code improvement suggestions based on tech updates {latest_date}\n\n')
    out.write(suggestion)

print(f'Suggestions written to {report_path}')

# Create PR via hub (if git repo exists)
if (REPO_ROOT / '.git').exists():
    branch = f'code-improve-{latest_date.replace("-", "")}'
    subprocess.run(['git', 'checkout', '-b', branch], cwd=REPO_ROOT, check=True)
    subprocess.run(['git', 'add', str(report_path)], cwd=REPO_ROOT, check=True)
    subprocess.run(['git', 'commit', '-m', f'Add code improvement suggestions {latest_date}'], cwd=REPO_ROOT, check=True)
    subprocess.run(['git', 'push', '-u', 'origin', branch], cwd=REPO_ROOT, check=True)
    subprocess.run(['hub', 'pull-request', '-m', f'[Improvement] Code suggestions {latest_date}', '-b', branch], cwd=REPO_ROOT, check=True)
    print('Pull request created.')
else:
    print('Git repo not found, skipping PR creation.')