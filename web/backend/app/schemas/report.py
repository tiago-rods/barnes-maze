"""Modelos para `/api/report/...` (US-25/26/29)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class SetGroupRequest(BaseModel):
    experiment_id: int
    group: str


class ExportTrialsRequest(BaseModel):
    experiment_id: int
    tempo_limite_s: float | None = None
    out_dir: str = "data/processed"
    config: str = "configs/default.yaml"


class ExportProbesRequest(BaseModel):
    experiment_id: int
    out_dir: str = "data/processed"


class Pendencia(BaseModel):
    trial_id: int
    motivo: str


class ExportResult(BaseModel):
    path: str
    count: int
    files: list[str] = []
    pendencias: list[Pendencia]
    avisos: list[str] = []


class ConcordanceResult(BaseModel):
    """Resumo do relatório de concordância gerado pela web (US-29)."""

    status_geral: str
    status_label: str
    secoes: list[dict[str, Any]]
    fps_variavel: dict[str, Any]
    versao_definicoes: str | None
    markdown: str
    json_path: str
    avisos: list[str] = []
