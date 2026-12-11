"""API v1 router assembly."""

from __future__ import annotations

from fastapi import APIRouter

from linkedin_scheduler.api.v1.health import router as health_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
