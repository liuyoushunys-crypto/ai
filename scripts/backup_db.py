#!/usr/bin/env python3
"""Hourly backup of the SQLite database.
Copies /workspace/skills/virtual_company/company.db to /workspace/memory/db_backups/
with a timestamped filename.
"""
import os, shutil, datetime

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "company.db"))
BACKUP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../memory", "db_backups"))
os.makedirs(BACKUP_DIR, exist_ok=True)

now = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
backup_path = os.path.join(BACKUP_DIR, f"company_{now}.db")
shutil.copy2(DB_PATH, backup_path)
print(f"Database backup created at {backup_path}")
