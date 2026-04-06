# Virtual Software Development Company Skill

## Description

This skill creates a **virtual software development company** with essential roles:
- CEO
- CTO
- Product Manager (PM)
- Industry Researcher
- Finance Officer
- Coordinator
- Developers (multiple)
- Testers (multiple)

It then launches a **brain‑storming session** where each role, represented by an independent OpenClaw sub‑agent, discusses the **first R&D project** for the startup. The skill automatically:
1. Builds a local SQLite database (`company.db`) to store role definitions and brainstorming transcripts.
2. Fetches a concise industry outlook (software development market 2025‑2026) using `web_fetch` (single network request, token‑saver compliant).
3. Spawns parallel sub‑agents for every role, passing them a prompt that includes their persona and the industry outlook.
4. Collects each sub‑agent’s output, stores it in the database, and aggregates a **project proposal**.
5. Returns the aggregated proposal as the skill’s result.

## Input Parameters (JSON)

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `company_name` | string | ✅ | Name of the virtual company (e.g., "Nimbus Labs"). |
| `industry_query` | string | optional | Custom query for industry outlook. Default: "software development market outlook 2025 2026" |
| `developer_count` | integer | optional (default 2) | Number of developer sub‑agents. |
| `tester_count` | integer | optional (default 1) | Number of tester sub‑agents. |
| `max_brainstorm_rounds` | integer | optional (default 1) | How many rounds of discussion (for future extension). |

## Files

- `company_setup.py` – creates SQLite DB, inserts role records, and provides helper functions.
- `brainstorm_skill.py` – orchestrates the whole process: fetches industry data, spawns sub‑agents, gathers results, writes transcript, and builds the final project proposal.

## Usage Example (OpenClaw JSON)
```json
{
  "action": "run_skill",
  "skill": "virtual_company",
  "input": {
    "company_name": "Nimbus Labs",
    "developer_count": 3,
    "tester_count": 2,
    "industry_query": "software development market outlook 2026"
  }
}
```
The skill will respond with a markdown summary of the first R&D project, plus a short transcript of each role’s contribution.

---

## Implementation Details

1. **company_setup.py** creates `company.db` with two tables:
   ```sql
   CREATE TABLE IF NOT EXISTS roles(id TEXT PRIMARY KEY, name TEXT, description TEXT);
   CREATE TABLE IF NOT EXISTS brainstorm(session_id TEXT, role_id TEXT, content TEXT, timestamp INTEGER);
   ```
   It inserts the standard roles plus the requested number of developers and testers.

2. **brainstorm_manager.py** performs the following steps (all local except the single `web_fetch` call):
   - Calls `web_fetch` with the provided `industry_query` (cached for 24 h). The returned snippet is stored as `industry_outlook`.
   - For each role, builds a prompt like:
     ```text
     You are the <ROLE> of the startup "<company_name>". The software development market is expected to ... (industry_outlook). Participate in a brainstorming session to decide the company’s first R&D project. Share your ideas, concerns, and suggestions.
     ```
   - Launches a sub‑agent via `sessions_spawn` (`runtime=subagent`, `mode=run`, `timeoutSeconds=180`). The sub‑agent returns a short paragraph.
   - After all sub‑agents finish (using `process(action=poll)`), the manager writes each response into `company.db` and concatenates them.
   - A simple aggregation heuristic picks the **most frequently mentioned theme** (e.g., "AI‑assisted code completion", "low‑code platform", "cloud‑native observability") and formulates a one‑sentence project proposal.
   - Returns a markdown document containing:
     * Industry outlook excerpt.
     * Each role’s contribution.
     * The final proposed project.

## Dependencies

- Python 3 (standard library only).
- `sqlite3` (built‑in).
- `urllib.request` for the single `web_fetch` request.

All operations respect the global rules: **local‑first**, **token‑saver**, **sub‑agent parallelism**, and **no unnecessary network traffic**.
