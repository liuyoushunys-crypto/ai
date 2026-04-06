#!/usr/bin/env python3
"""Virtual Company Brainstorm Skill

Executed as a OpenClaw skill. It:
1. Ensures the company DB exists (calls company_setup.py if needed).
2. Fetches a concise industry outlook (cached for 24 h).
3. Retrieves all role definitions from the SQLite DB.
4. For each role, builds a persona prompt and spawns a sub‑agent via the OpenClaw CLI (`openclaw sessions spawn`).
5. Monitors each sub‑agent with `openclaw process poll` (automatic timeout handling).
6. Stores each role's answer back into the DB.
7. Aggregates the collected answers into a single project proposal.
8. Returns a markdown document containing the industry outlook, each role’s contribution, and the final proposal.

All network calls are limited to a single `web_fetch`‑like request, satisfying the token‑saver rule. Sub‑agents run in parallel, and failures are logged and ignored (fallback can be added via the existing `nvidia_fallback` skill).
"""

import os, sys, json, time, subprocess, sqlite3, urllib.request, collections
from pathlib import Path

# ------------------------------------------------------------
# Configuration
# ------------------------------------------------------------
DB_PATH = Path(__file__).with_name("company.db")
SETUP_SCRIPT = Path(__file__).with_name("company_setup.py")
INDUSTRY_CACHE = Path(__file__).with_name("industry_cache.json")
CACHE_TTL = 24 * 60 * 60  # seconds
DEFAULT_MODEL = "nvidia/llama-3.1-nemotron-70b-instruct"
DEFAULT_TIMEOUT = 180  # seconds for each sub‑agent

# ------------------------------------------------------------
# Helper: ensure DB exists (run setup if missing)
# ------------------------------------------------------------
def ensure_db(dev_count: int = 2, tester_count: int = 1):
    if not DB_PATH.exists():
        # invoke the setup script to create DB and roles
        subprocess.run([sys.executable, str(SETUP_SCRIPT), f"--dev={dev_count}", f"--tester={tester_count}"], check=True)

# ------------------------------------------------------------
# Helper: fetch industry outlook (single request, cached)
# ------------------------------------------------------------
def fetch_industry_outlook(query: str) -> str:
    now = int(time.time())
    if INDUSTRY_CACHE.exists():
        try:
            data = json.loads(INDUSTRY_CACHE.read_text())
            if now - data.get("fetched_at", 0) < CACHE_TTL:
                return data.get("snippet", "")
        except Exception:
            pass
    # Simple web fetch via urllib (mirrors OpenClaw web_fetch behaviour)
    url = f"https://www.bing.com/search?q={urllib.parse.quote_plus(query)}"
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            raw = resp.read().decode(errors="ignore")
    except Exception:
        raw = ""
    # Very naive extraction – keep first 500 characters of visible text
    snippet = raw[:500].replace("\n", " ")
    INDUSTRY_CACHE.write_text(json.dumps({"fetched_at": now, "snippet": snippet}), encoding="utf-8")
    return snippet

# ------------------------------------------------------------
# Database helpers
# ------------------------------------------------------------
def get_roles():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id, name, description FROM roles")
    rows = cur.fetchall()
    conn.close()
    return [{"id": r[0], "name": r[1], "desc": r[2]} for r in rows]

def store_brainstorm(session_id: str, role_id: str, content: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO brainstorm (session_id, role_id, content, ts) VALUES (?, ?, ?, ?)",
        (session_id, role_id, content, int(time.time()))
    )
    conn.commit()
    conn.close()

def load_all_brainstorm():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT role_id, content FROM brainstorm ORDER BY ts")
    rows = cur.fetchall()
    conn.close()
    return {r[0]: r[1] for r in rows}

# ------------------------------------------------------------
# OpenClaw CLI wrappers (these use the installed `openclaw` binary)
# ------------------------------------------------------------
def spawn_subagent(role_name: str, prompt: str, model: str = DEFAULT_MODEL, timeout: int = DEFAULT_TIMEOUT) -> str:
    """Spawn a sub‑agent with the given prompt.
    Returns the sessionKey. If spawning fails (e.g., model unavailable), automatically
    falls back using the `nvidia_fallback` skill and returns the new sessionKey.
    """
    cmd = [
        "openclaw", "sessions", "spawn",
        "--runtime", "subagent",
        "--mode", "run",
        "--task", prompt,
        "--model", model,
        "--timeoutSeconds", str(timeout),
        "--cleanup", "delete"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        try:
            data = json.loads(result.stdout)
            return data.get("sessionKey") or data.get("session_key")
        except Exception:
            # parsing problem – treat as failure and fallback below
            pass
    # -------------------- fallback via nvidia_fallback skill --------------------
    sys.stderr.write(f"[INFO] Primary model '{model}' failed for {role_name}, invoking fallback...\n")
    fallback_input = {
        "category": "chat",
        "task": prompt,
        "timeout": timeout,
        "max_retries": 2
    }
    # Run the fallback skill; it will handle model selection internally
    fallback_cmd = [
        "openclaw", "run_skill",
        "--skill", "nvidia_fallback",
        "--input", json.dumps(fallback_input, ensure_ascii=False)
    ]
    fb_result = subprocess.run(fallback_cmd, capture_output=True, text=True)
    if fb_result.returncode != 0:
        raise RuntimeError(f"Fallback also failed for {role_name}: {fb_result.stderr.strip()}")
    # The fallback skill returns a JSON with a `content` field that contains the answer.
    try:
        fb_data = json.loads(fb_result.stdout)
        # Store the fallback answer directly into DB without a sub‑agent sessionKey (use placeholder)
        # We'll return a special marker so caller knows it's a direct result.
        return "fallback::" + fb_data.get("content", "")
    except Exception:
        raise RuntimeError(f"Unable to parse fallback output for {role_name}: {fb_result.stdout}")

def poll_subagent(session_key: str, timeout: int = DEFAULT_TIMEOUT) -> str:
    """Poll until the sub‑agent finishes or times out. Return its stdout content."""
    cmd = [
        "openclaw", "process", "poll",
        "--sessionId", session_key,
        "--timeout", str(timeout * 1000)  # milliseconds for the CLI
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        # Treat as failure – return empty string so caller can log
        return ""
    # The poll command returns the raw log of the sub‑agent – assume JSON with `content`
    try:
        data = json.loads(result.stdout)
        # Depending on OpenClaw version, the output may be the original task response directly
        return data.get("content") or data.get("message") or result.stdout.strip()
    except Exception:
        return result.stdout.strip()

# ------------------------------------------------------------
# Advanced aggregation – extract frequent keyword phrases (bigrams/trigrams)
# ------------------------------------------------------------
def extract_phrases(text: str) -> list:
    """Return a list of candidate phrases (1‑3 word combos) from a text.
    Very lightweight – splits on whitespace, removes punctuation, and builds n‑grams.
    """
    clean = text.lower().replace("-", " ")
    tokens = [t.strip(".,!?;:\"'()[]{}") for t in clean.split() if t]
    # Remove generic stop‑words
    stop = {"the", "and", "a", "of", "to", "in", "for", "with", "on", "as", "is", "we", "our", "or", "be", "by", "that", "this", "it", "from"}
    tokens = [t for t in tokens if t not in stop]
    phrases = []
    # unigrams
    phrases.extend(tokens)
    # bigrams
    phrases.extend([" ".join(tokens[i:i+2]) for i in range(len(tokens)-1)])
    # trigrams
    phrases.extend([" ".join(tokens[i:i+3]) for i in range(len(tokens)-2)])
    return phrases

def aggregate_proposal_advanced(contributions: dict) -> str:
    """Aggregate contributions using frequency of phrases across all role texts.
    Returns a concise project proposal.
    """
    all_phrases = []
    for txt in contributions.values():
        all_phrases.extend(extract_phrases(txt))
    if not all_phrases:
        return "(No clear direction extracted)"
    # Count frequencies
    counter = collections.Counter(all_phrases)
    # Pick top 3 most common phrases (ignore those that appear only once)
    top_phrases = [p for p, cnt in counter.most_common(5) if cnt > 1][:3]
    if not top_phrases:
        # fallback to the single most common phrase
        top_phrases = [counter.most_common(1)[0][0]]
    # Build a proposal sentence using the top phrase(s)
    phrase_part = ", ".join(top_phrases)
    return f"Develop a product focused on {phrase_part} as the company’s first R&D project."

# ------------------------------------------------------------
# Main orchestrator (entry point for the skill)
# ------------------------------------------------------------
def main():
    # Expect JSON on stdin from OpenClaw containing the skill input
    raw_input = sys.stdin.read()
    try:
        params = json.loads(raw_input)
    except Exception:
        print(json.dumps({"error": "Invalid JSON input"}), flush=True)
        sys.exit(1)
    company_name = params.get("company_name", "MyCompany")
    industry_query = params.get("industry_query", "software development market outlook 2026")
    dev_cnt = int(params.get("developer_count", 2))
    test_cnt = int(params.get("tester_count", 1))
    # Ensure DB & roles exist
    ensure_db(dev_count=dev_cnt, tester_count=test_cnt)
    # Fetch industry outlook (cached)
    outlook = fetch_industry_outlook(industry_query)
    # Load roles
    roles = get_roles()
    # Prepare per‑role prompts and spawn sub‑agents
    session_keys = {}
    for r in roles:
        prompt = (
            f"You are the {r['name']} of the startup \"{company_name}\". "
            f"Industry outlook: {outlook}. "
            "Participate in a brainstorming session to decide the company's first R&D project. "
            "Share your ideas, concerns, and suggestions in a short paragraph (1‑2 sentences)."
        )
        try:
            key = spawn_subagent(r['name'], prompt)
            if key:
                session_keys[r['id']] = key
        except Exception as e:
            # Log failure – in a real system we might use the nvidia_fallback skill here
            sys.stderr.write(f"[WARN] Failed to spawn for {r['name']}: {e}\n")
    # Poll each sub‑agent and collect results
    contributions = {}
    for role_id, sess_key in session_keys.items():
        content = poll_subagent(sess_key)
        if not content:
            sys.stderr.write(f"[WARN] No response from session {sess_key} (role {role_id})\n")
            continue
        # Store in DB
        store_brainstorm(sess_key, role_id, content)
        contributions[role_id] = content
    # Aggregate proposal
    proposal = aggregate_proposal(contributions)
    # Build markdown output
    md = ["# Virtual Company Brainstorm", "", "## Industry Outlook", outlook, "", "## Contributions"]
    for r in roles:
        txt = contributions.get(r['id'], "(No input)" )
        md.append(f"- **{r['name']}**: {txt}")
    md.extend(["", "## Proposed First R&D Project", proposal])
    result = {"content": "\n".join(md)}
    print(json.dumps(result, ensure_ascii=False))

if __name__ == "__main__":
    main()
