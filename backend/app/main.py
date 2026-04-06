"""FastAPI entry point for Nimbus Code backend.
Provides a minimal /v1/completions endpoint (placeholder).
"""

from fastapi import FastAPI
from .api.completions import router as completions_router

app = FastAPI(title="Nimbus Code Backend", version="0.1")

# Mount the completions router under /v1
app.include_router(completions_router, prefix="/v1")
