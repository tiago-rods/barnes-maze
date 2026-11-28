"""`/api/report/...` — exportações (US-25/26), concordância (US-29) e download.

Só orquestra: a exportação é `barnes.report.export` e a concordância é
`barnes.report.concordancia_run`, as mesmas funções da CLI (`barnes report ...`). Tudo
síncrono (lê o banco e grava arquivos; nunca abre vídeo). O download só serve arquivos
de `data/processed` e `data/reports` (`barnes.report.downloads`); fora disso, 403.
"""

from __future__ import annotations

from pathlib import Path

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from barnes.db.export import ExportError, set_experiment_group
from barnes.metrics.latency import load_time_limit
from barnes.provenance import DEFAULT_THRESHOLDS_PATH
from barnes.report.concordancia import STATUS_LABEL
from barnes.report.concordancia_run import WEB_OUTPUT, build_concordance, write_concordance
from barnes.report.downloads import DownloadForbidden, media_type, resolve_download
from barnes.report.export import ExportOutcome, export_probes_csv, export_trials_csv

from ..deps import get_db
from ..schemas.report import (
    ConcordanceResult,
    ExportProbesRequest,
    ExportResult,
    ExportTrialsRequest,
    Pendencia,
    SetGroupRequest,
)

router = APIRouter(prefix="/api/report", tags=["report"])

INLINE_SUFFIXES = {".png", ".svg"}


def _result(outcome: ExportOutcome) -> ExportResult:
    return ExportResult(
        path=outcome.path.as_posix(),
        count=outcome.count,
        files=[path.as_posix() for path in outcome.files],
        pendencias=[Pendencia(trial_id=p.trial_id, motivo=p.motivo) for p in outcome.pendencias],
        avisos=list(outcome.avisos),
    )


@router.post("/set-group", status_code=204)
def set_group(request: SetGroupRequest, conn: psycopg.Connection = Depends(get_db)) -> None:
    group = request.group.strip()
    if not group:
        raise HTTPException(status_code=400, detail="Informe o grupo (ex.: WT ou mutante).")
    try:
        set_experiment_group(conn, request.experiment_id, group)
    except ExportError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/trials", response_model=ExportResult)
def export_trials(
    request: ExportTrialsRequest, conn: psycopg.Connection = Depends(get_db)
) -> ExportResult:
    limite = (
        request.tempo_limite_s
        if request.tempo_limite_s is not None
        else load_time_limit(Path(request.config))
    )
    return _result(
        export_trials_csv(
            conn, request.experiment_id, out_dir=Path(request.out_dir), tempo_limite_s=limite
        )
    )


@router.post("/probes", response_model=ExportResult)
def export_probes(
    request: ExportProbesRequest, conn: psycopg.Connection = Depends(get_db)
) -> ExportResult:
    return _result(export_probes_csv(conn, request.experiment_id, out_dir=Path(request.out_dir)))


@router.post("/concordancia", response_model=ConcordanceResult)
def concordancia() -> ConcordanceResult:
    """Gera o relatório de concordância em `data/reports/concordancia/` (nunca em `docs/`)."""
    report, avisos = build_concordance(dados=Path("data"), config=DEFAULT_THRESHOLDS_PATH)
    md_path, json_path = write_concordance(report, WEB_OUTPUT)
    record = report.as_record()
    return ConcordanceResult(
        status_geral=report.status_geral.value,
        status_label=STATUS_LABEL[report.status_geral],
        secoes=record["secoes"],
        fps_variavel=record["fps_variavel"],
        versao_definicoes=report.versao_definicoes,
        markdown=md_path.as_posix(),
        json_path=json_path.as_posix(),
        avisos=list(avisos),
    )


@router.get("/download")
def download(path: str) -> FileResponse:
    try:
        file_path = resolve_download(path)
    except DownloadForbidden as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if file_path.suffix.lower() in INLINE_SUFFIXES:
        # Imagens são exibidas no Dashboard (<img>), não baixadas.
        return FileResponse(file_path, media_type=media_type(file_path))
    return FileResponse(file_path, media_type=media_type(file_path), filename=file_path.name)
