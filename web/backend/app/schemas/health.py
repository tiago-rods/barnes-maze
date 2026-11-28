"""Modelo de `GET /api/health`."""

from __future__ import annotations

from pydantic import BaseModel


class ComponentHealth(BaseModel):
    ok: bool
    detail: str


class Health(BaseModel):
    ok: bool
    database: ComponentHealth
    pending_migrations: list[str] = []
    queue: ComponentHealth
    workers: int
    workers_health: ComponentHealth
