"""FastAPI app.  Run:  uv run uvicorn app.main:app --reload"""

from __future__ import annotations

import logging

from fastapi import FastAPI

from app.api import analyse, cases, health, mobile, webhooks

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Suraksha-Pay API", version="0.1.0")
app.include_router(health.router)
app.include_router(analyse.router)
app.include_router(webhooks.router)
app.include_router(cases.router)
app.include_router(mobile.router)
