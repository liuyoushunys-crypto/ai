#!/usr/bin/env python3
"""Periodically query NVIDIA NIM model list and select the best available model.

The script:
1. Reads the NIM API key from the environment variable ``NIM_API_KEY``.
2. Calls ``https://integrate.api.nvidia.com/v1/models`` (GET) with the Bearer token.
3. Filters models that are ``status == "READY"``.
4. Chooses a model according to a simple heuristic – the model with the highest
   ``maxTokens`` (if present) or, as a fallback, the one with the longest name.
5. Writes the selected model ID to ``/workspace/memory/best_model.txt``.
   This file can be read by the backend service to decide which model to use.
"""
import os, sys, json, urllib.request, datetime

API_URL = "https://integrate.api.nvidia.com/v1/models"
TOKEN = os.getenv("NIM_API_KEY", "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")
OUTPUT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../memory", "best_model.txt"))

def fetch_models():
    req = urllib.request.Request(API_URL)
    req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    return json.loads(data)

def select_best(models):
    # Keep only ready models
    ready = [m for m in models if m.get("status") == "READY"]
    if not ready:
        return None
    # Prefer model with highest maxTokens if the field exists
    def sort_key(m):
        return (
            m.get("maxTokens", 0),  # primary
            len(m.get("modelId", ""))  # secondary fallback
        )
    best = max(ready, key=sort_key)
    return best.get("modelId")

def main():
    try:
        payload = fetch_models()
        models = payload.get("data", [])
        best_id = select_best(models)
        if not best_id:
            print("No ready model found.", file=sys.stderr)
            return
        # Write to file (overwrite with latest selection and timestamp)
        os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
        with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
            f.write(f"# Best model selected at {datetime.datetime.now().isoformat()}\n")
            f.write(best_id)
        # Append selection to a persistent log for audit
        log_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../memory", "model_selection_log.md"))
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as log_f:
            log_f.write(f"- {datetime.datetime.now().isoformat()} – selected model: {best_id}\n")
        print(f"Selected best model: {best_id}")
    except Exception as e:
        print(f"Error selecting best model: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
