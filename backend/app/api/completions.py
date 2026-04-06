"""Completions endpoint for AI code assistance.
Integrates with NVIDIA NIM's Chat Completion API.
The NVIDIA API key is read from the environment variable ``NIM_API_KEY``.
If the variable is missing, the hard‑coded key from memory will be used.
"""

import os
import json
import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Any

router = APIRouter()

class Message(BaseModel):
    role: str = Field(..., description="Role of the sender, e.g., 'user' or 'assistant'")
    content: str = Field(..., description="Message content")

class CompletionRequest(BaseModel):
    model: str = Field(..., description="Model identifier, e.g., nvidia/llama-3.1-nemotron-70b-instruct")
    messages: List[Message] = Field(..., description="Chat messages in chronological order")
    max_tokens: int | None = None
    temperature: float | None = None

# Retrieve the NVIDIA NIM API key – prefer env var, fallback to stored key
NIM_API_KEY = os.getenv(
    "NIM_API_KEY",
    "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"
)

NIM_ENDPOINT = "https://integrate.api.nvidia.com/v1/chat/completions"

@router.post("/completions")
async def create_completion(req: CompletionRequest):
    # Validate that at least one user message is present
    if not any(m.role == "user" for m in req.messages):
        raise HTTPException(status_code=400, detail="At least one user message required")

    # Prepare payload for NVIDIA NIM
    payload = {
        "model": req.model,
        "messages": [{"role": m.role, "content": m.content} for m in req.messages],
        "max_tokens": req.max_tokens,
        "temperature": req.temperature,
    }
    # Remove None values to keep payload clean
    payload = {k: v for k, v in payload.items() if v is not None}

    headers = {
        "Authorization": f"Bearer {NIM_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        resp = requests.post(NIM_ENDPOINT, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(status_code=502, detail=f"NVIDIA NIM request failed: {e}")

    # Return the JSON response directly (FastAPI will serialize it)
    return resp.json()
