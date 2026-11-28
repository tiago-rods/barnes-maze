"""`POST /api/longitudinal/similarity` — enfileira a matriz DTW (US-24), sob demanda."""

from __future__ import annotations

from fastapi import APIRouter

from ..jobs.similarity_jobs import run_similarity
from ..jobs.tracking import enqueue_tracked
from ..schemas.jobs import JobEnqueued
from ..schemas.longitudinal import SimilarityRequest

router = APIRouter(prefix="/api/longitudinal", tags=["longitudinal"])


@router.post("/similarity", response_model=JobEnqueued, status_code=202)
def similarity(request: SimilarityRequest) -> JobEnqueued:
    """Só roda quando o operador pede; o resultado vem no `result` do job."""
    job_id = enqueue_tracked(run_similarity, request.model_dump(), kind="similarity", trial_id=None)
    return JobEnqueued(job_id=job_id)
