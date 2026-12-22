"""Pydantic v2 response schemas for health and readiness endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class HealthLiveResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str
    environment: str
    timestamp: datetime


class DependencyStatus(BaseModel):
    status: Literal["up", "down", "not_configured"]
    detail: str


class HealthReadyResponse(BaseModel):
    status: Literal["ready", "degraded"]
    service: str
    version: str
    timestamp: datetime
    database: DependencyStatus
    ai_provider: DependencyStatus
