#!/usr/bin/env python3
"""Fetch latest competitor information (docs, GitHub repos, news) and store.

- Reads a JSON config file `competitor_sources.json` with entries:
  {"name": "RepoName", "type": "github"|"doc"|"news", "url": "..."}
- For `github` type, uses the GitHub API to fetch the repository README (raw).
- For `doc` and `news`, fetches the page via a simple GET and extracts the title.
- Appends new items (deduped by URL) to a daily markdown file under
  `/workspace/memory/competitor_updates_YYYY-MM-DD.md`.
- This file can be reviewed manually or imported into product feature docs.
"""
import os, json, datetime, hashlib, urllib.request, pathlib, sys, time

CONFIG_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "competitor_sources.json"))
MEMORY_DIR = pathlib.Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../memory")))
OUTPUT_PATH = MEMORY_DIR / f"competitor_updates_{datetime.date.today().isoformat()}.md"

def load_config():
    if not os.path.exists(CONFIG_PATH):
        print(f"Config file not found: {CONFIG_PATH}", file=sys.stderr)
        return []
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f).get("sources", [])

def fetch_url(url, retries=3, timeout=15):
    # Common header to avoid 403 blocks
    headers = {"User-Agent": "Mozilla/5.0 (compatible; OpenClaw/1.0)"}
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode('utf-8', errors='ignore')
        except Exception as e:
            if attempt == retries:
                print(f"Error fetching {url}: {e}", file=sys.stderr)
                return None
            else:
                # brief back‑off before retrying
                time.sleep(5)
                continue

def extract_title(html):
    # naive title extraction
    start = html.find('<title>')
    if start != -1:
        end = html.find('</title>', start)
        if end != -1:
            return html[start+7:end].strip()
    return "(no title)"

def fetch_github_readme(url):
    # Convert to raw URL if possible
    if url.endswith('/'):
        url = url[:-1]
    raw = url.replace('github.com', 'raw.githubusercontent.com') + '/master/README.md'
    return fetch_url(raw, retries=2)

def log_error(name, url, err_msg):
    """Append a fetch error to a daily error log file."""
    error_path = MEMORY_DIR / f"competitor_errors_{datetime.date.today().isoformat()}.md"
    timestamp = datetime.datetime.now().isoformat()
    entry = f"- [{name}]({url}) – {err_msg} – {timestamp}"
    os.makedirs(MEMORY_DIR, exist_ok=True)
    with open(error_path, 'a', encoding='utf-8') as ef:
        ef.write(entry + "\n")

def main():
    sources = load_config()
    if not sources:
        return
    processed = set()
    # Load existing URLs to avoid duplicates (both from previous runs and this run)
    if OUTPUT_PATH.exists():
        with open(OUTPUT_PATH, 'r', encoding='utf-8') as f:
            for line in f:
                if line.startswith('- ['):
                    parts = line.split('](')
                    if len(parts) == 2:
                        url = parts[1].split(')')[0]
                        processed.add(url)
    new_entries = []
    for src in sources:
        name = src.get('name')
        typ = src.get('type')
        url = src.get('url')
        if not url or url in processed:
            continue
        content = None
        title = None
        if typ == 'github':
            content = fetch_github_readme(url)
            title = f"GitHub repo {name} README"
        else:
            html = fetch_url(url)
            if not html:
                log_error(name, url, "fetch failed (null response)")
                continue
            title = extract_title(html)
            content = html[:200]  # preview snippet
        if content:
            entry = f"- [{title}]({url})  \n  _Fetched at {datetime.datetime.now().isoformat()}_"
            new_entries.append(entry)
            processed.add(url)
        else:
            log_error(name, url, "empty content after fetch")
    if new_entries:
        os.makedirs(MEMORY_DIR, exist_ok=True)
        with open(OUTPUT_PATH, 'a', encoding='utf-8') as out:
            out.write("\n## New competitor updates " + datetime.datetime.now().strftime('%H:%M') + "\n")
            for e in new_entries:
                out.write(e + "\n")
        print(f"Added {len(new_entries)} competitor updates to {OUTPUT_PATH}")
    else:
        print("No new competitor updates.")

if __name__ == '__main__':
    main()
