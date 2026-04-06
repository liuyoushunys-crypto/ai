#!/usr/bin/env python3
"""Setup SQLite DB for the virtual company.
Creates `company.db` with tables for roles and brainstorming transcripts.
"""
import os, sqlite3, sys

DB_FILE = os.path.join(os.path.dirname(__file__), "company.db")

def init_db(developer_count=2, tester_count=1):
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    # Roles table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS roles(
            id TEXT PRIMARY KEY,
            name TEXT,
            description TEXT
        )
    """)
    # Brainstorm transcripts
    cur.execute("""
        CREATE TABLE IF NOT EXISTS brainstorm(
            session_id TEXT,
            role_id TEXT,
            content TEXT,
            ts INTEGER
        )
    """)
    # Insert standard roles (static IDs)
    roles = [
        ("ceo", "CEO", "Chief Executive Officer – defines vision and business strategy."),
        ("cto", "CTO", "Chief Technology Officer – oversees tech direction and architecture."),
        ("pm", "Product Manager", "Defines product roadmap and aligns stakeholders."),
        ("researcher", "Industry Researcher", "Collects market trends and competitive analysis."),
        ("finance", "Finance Officer", "Handles budgeting and financial modelling."),
        ("coordinator", "Coordinator", "Facilitates communication between all roles."),
    ]
    # Add dynamic developer / tester entries
    for i in range(1, developer_count+1):
        roles.append((f"dev{i}", f"Developer #{i}", "Writes code, builds prototypes, implements features."))
    for i in range(1, tester_count+1):
        roles.append((f"tester{i}", f"Tester #{i}", "Designs test cases, performs QA, ensures quality."))
    # Insert or ignore (avoid duplicates)
    for r in roles:
        cur.execute("INSERT OR IGNORE INTO roles (id, name, description) VALUES (?,?,?)", r)
    conn.commit()
    conn.close()
    print(f"[INFO] Database initialized at {DB_FILE} with {len(roles)} roles.")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Initialize virtual company DB")
    parser.add_argument("--dev", type=int, default=2, help="Number of developer roles")
    parser.add_argument("--tester", type=int, default=1, help="Number of tester roles")
    args = parser.parse_args()
    init_db(developer_count=args.dev, tester_count=args.tester)
