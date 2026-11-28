"""Modelo para `POST /api/longitudinal/similarity` (US-24)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class SimilarityRequest(BaseModel):
    experiment_id: int
    fase: Literal["habituation", "acquisition", "probe"] | None = "acquisition"
    trial_ids: list[int] | None = None
