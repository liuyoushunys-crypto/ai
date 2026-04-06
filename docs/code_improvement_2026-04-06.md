# Code improvement suggestions based on tech updates 2026-04-06

## 📦 Nimbus Code – Modernisation Plan (FastAPI 0.111 + React 19)

Below is a **ready‑to‑copy** list of concrete changes you can drop into the repo.  
Each bullet tells you:

* **File(s) to touch** – relative to the project root.  
* **Why** – the benefit of the new FastAPI 0.111 / React 19 feature.  
* **Exact code snippet** – add‑or‑replace block (no need to edit anything else).

> **⚠️ Prerequisites**  
> * Upgrade the Python runtime to **3.12** (required for FastAPI 0.111).  
> * Pin backend dependencies: `fastapi==0.111.*`, `uvicorn[standard]==0.30.*`, `pydantic==2.*`.  
> * Pin frontend dependencies: `react@19.0`, `react-dom@19.0`, `react-router-dom@7`, `vite@5` (or your bundler of choice).  

---

### 1️⃣ Upgrade FastAPI Core & Leverage `Annotated` Request/Response Models  

| File | Change | Code |
|------|--------|------|
| **backend/app/api/v1/schemas/user.py** | Use `Annotated` + `Field` for stricter OpenAPI docs (FastAPI 0.111 auto‑expands `Annotated`). | ```python\nfrom typing import Annotated\nfrom pydantic import BaseModel, Field, EmailStr\n\nclass UserCreate(BaseModel):\n    email: Annotated[EmailStr, Field(..., description=\"User e‑mail (must be unique)\")]\n    password: Annotated[str, Field(..., min_length=8, description=\"Plain‑text password\")]\n``` |
| **backend/app/api/v1/endpoints/users.py** | Switch endpoint signatures to use the new `Annotated` models. | ```python\nfrom fastapi import APIRouter, Depends, status\nfrom typing import Annotated\nfrom ..schemas.user import UserCreate, UserRead\nfrom ..services.user import create_user, get_user\n\nrouter = APIRouter(prefix=\"/users\", tags=[\"users\"])\n\n@router.post(\"/\", response_model=UserRead, status_code=status.HTTP_201_CREATED)\nasync def register_user(payload: Annotated[UserCreate, Depends()]):\n    return await create_user(payload)\n``` |

**Benefit** – Cleaner type hints, richer OpenAPI docs *without* extra `Body`/`Query` objects.

---

### 2️⃣ Centralised Lifespan & Async Resource Management  

| File | Change | Code |
|------|--------|------|
| **backend/app/main.py** | Replace the old `startup/shutdown` events with the new `lifespan` context manager (FastAPI 0.111). | ```python\nfrom fastapi import FastAPI\nfrom contextlib import asynccontextmanager\nfrom .database import async_engine, async_sessionmaker\n\n@asynccontextmanager\nasync def lifespan(app: FastAPI):\n    # ---- startup ----\n    async with async_engine.begin() as conn:\n        await conn.run_sync(Base.metadata.create_all)\n    yield  # <-- the app runs here\n    # ---- shutdown ----\n    await async_engine.dispose()\n\napp = FastAPI(title=\"Nimbus Code API\", version=\"0.1.0\", lifespan=lifespan)\n\n# include routers as before …\n``` |

**Benefit** – One‑stop async init/teardown, no hidden `@app.on_event` decorators, and works seamlessly with ASGI servers that support lifespan (e.g., `uvicorn>=0.30`).

---

### 3️⃣ Built‑in Rate Limiting (FastAPI 0.111)  

| File | Change | Code |
|------|--------|------|
| **backend/app/dependencies.py** | Export a reusable `RateLimiter` dependency. | ```python\nfrom fastapi import Request, HTTPException, status\nfrom fastapi.limiter import RateLimiter  # new in 0.111\n\n# 