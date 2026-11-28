"""Job RQ: similaridade de trajetórias (US-24), sob demanda a partir do Dashboard.

Só orquestra: o cálculo é `barnes.longitudinal.run.compute_similarity`, a mesma função
da CLI `barnes longitudinal similarity`. Continua sob demanda (RN05): este job só é
enfileirado por `POST /api/longitudinal/similarity`, nunca por outra etapa. Sem o extra
`longitudinal`, `MissingLongitudinalExtraError` vira a mensagem de falha do job, com o
comando para instalar.
"""

from __future__ import annotations

from pathlib import Path

from rq import get_current_job

from barnes.db.connection import get_connection
from barnes.db.jobs import mark_failed, mark_finished, mark_started
from barnes.longitudinal.run import compute_similarity
from barnes.provenance import DEFAULT_THRESHOLDS_PATH
from barnes.report.similarity import HEATMAP_FILE, MANIFEST_FILE, MATRIX_FILE


def run_similarity(
    *,
    experiment_id: int,
    fase: str | None = None,
    trial_ids: list[int] | None = None,
    out_dir: str = "data/reports/similarity",
    config: str | None = None,
    dsn: str | None = None,
) -> dict:
    job = get_current_job()
    with get_connection(dsn) as conn:
        mark_started(conn, job.id)
    try:
        run = compute_similarity(
            experiment_id=experiment_id,
            trial_ids=trial_ids,
            fase=fase,
            saida=Path(out_dir),
            config=Path(config) if config else DEFAULT_THRESHOLDS_PATH,
            dsn=dsn,
        )
    except Exception as exc:
        with get_connection(dsn) as conn:
            mark_failed(conn, job.id, str(exc) or type(exc).__name__)
        raise
    with get_connection(dsn) as conn:
        mark_finished(conn, job.id, None)
    directory = run.directory
    return {
        "resumo": run.resumo,
        "directory": directory.as_posix(),
        "matriz": (directory / MATRIX_FILE).as_posix(),
        "manifesto": (directory / MANIFEST_FILE).as_posix(),
        "heatmap": (directory / HEATMAP_FILE).as_posix(),
        "trial_ids": run.manifest["trial_ids"],
        "excluidos": list(run.excluidos),
        "avisos": list(run.avisos),
    }
