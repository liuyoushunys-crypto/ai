#!/usr/bin/env python3
"""Fetch latest tech news relevant to Nimbus Code and integrate into product notes.

- Uses public RSS feeds (Google News) for keywords: "AI low-code", "NVIDIA NIM",
  "React", "FastAPI", "Docker".
- Parses RSS XML, extracts title, link, and publication date.
- Appends new items to a markdown file under /workspace/memory/tech_updates_YYYY-MM-DD.md.
- Deduplicates by link to avoid repeats.
"""
import os, sys, datetime, hashlib, xml.etree.ElementTree as ET, urllib.request

# Configuration: list of RSS feed URLs (Google News queries)
import json

# Load feed configuration from JSON file (allows easy addition/removal of sources)
config_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "tech_sources.json"))
with open(config_path, "r", encoding="utf-8") as cfg:
    cfg_data = json.load(cfg)
FEEDS = [entry["url"] for entry in cfg_data.get("feeds", [])]

# Target markdown file – daily file under memory folder
today = datetime.date.today().isoformat()
output_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../memory", f"tech_updates_{today}.md"))
os.makedirs(os.path.dirname(output_path), exist_ok=True)

# Load existing links to deduplicate
existing_links = set()
if os.path.exists(output_path):
    with open(output_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("- ["):  # format: - [Title](link)
                start = line.find('(')+1
                end = line.find(')', start)
                if start>0 and end>start:
                    existing_links.add(line[start:end].strip())

new_entries = []
for feed_url in FEEDS:
    try:
        with urllib.request.urlopen(feed_url, timeout=20) as resp:
            data = resp.read()
        root = ET.fromstring(data)
        # Namespace handling – find all <item>
        for item in root.iter('item'):
            title = item.findtext('title') or 'No title'
            link = item.findtext('link') or ''
            pubDate = item.findtext('pubDate') or ''
            if link and link not in existing_links:
                entry_md = f"- [{title}]({link})  \n  _{pubDate}_"
                new_entries.append(entry_md)
                existing_links.add(link)
    except Exception as e:
        print(f"Error fetching {feed_url}: {e}", file=sys.stderr)

if new_entries:
    with open(output_path, "a", encoding="utf-8") as f:
        f.write("\n## New updates " + datetime.datetime.now().strftime("%H:%M") + "\n")
        for e in new_entries:
            f.write(e + "\n")
    print(f"Added {len(new_entries)} new tech updates to {output_path}")
else:
    print("No new updates found.")
