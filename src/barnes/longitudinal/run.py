"""Serviço da similaridade de trajetórias, sob demanda (US-24).

`compute_similarity` é a função única chamada pela CLI (`barnes longitudinal
similarity`) e pelo job web (`web/backend/app/jobs/similarity_jobs.py`). Lê do banco o
conjunto de trials (experimento e fase, ou ids) e, de cada um, a série de pose já
conferida (`cli_events.load_trajectory_inputs`: identidade, escala, FPS e recorte, sem
abrir o vídeo). Corta a janela, converte as posições para o referencial da sala
(`positions_to_room`, com a rotação de cada trial via `require_rotations`), reamostra e
calcula a matriz (`longitudinal.similarity`).

Grava só arquivos (`report.similarity`): `matriz.csv`, `manifesto.json` e
`heatmap.png`. Sem linha no banco: é análise sob demanda (RN05), fora do pipeline por
trial.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any
from uuid import uuid4

import numpy as np

from barnes.cli_events import EventInputs, load_trajectory_inputs
from barnes.db.connection import get_connection
from barnes.db.longitudinal import (
    SimilarityTrial,
    latest_entry_execution_id,
    list_similarity_trials,
    target_entry_time,
)
from barnes.geometry.reference_frame import (
    positions_to_room,
    require_rotations,
    target_hole_for_trial,
)
from barnes.longitudinal.similarity import (
    TrialWindow,
    Window,
    load_similarity_params,
    path_length_cm,
    resolve_window,
    similarity_matrix,
)
from barnes.metrics.latency import DEFAULT_DISTANCE_POINT, TargetEvent, load_time_limit
from barnes.pose.dataset import file_sha256, git_revision_record
from barnes.pose.trajectory import read_metadata
from barnes.provenance import (
    DEFAULT_THRESHOLDS_PATH,
    PACKAGE_DIR,
    GitState,
    thresholds_snapshot,
)
from barnes.report.similarity import export_similarity

SIMILARITY_COMMAND = "longitudinal similarity"
POOR_QUALITY = "insuficiente"


@dataclass(frozen=True)
class PreparedTrial:
    """Trajetória de um trial pronta para a comparação, com o que entra no manifesto."""

    row: SimilarityTrial
    inputs: EventInputs
    window: TrialWindow
    points_room: np.ndarray
    entry_execucao_id: int | None


@dataclass(frozen=True)
class SimilarityRun:
    """Resultado de uma rodada: onde ficou e o que o operador precisa saber.

    Attributes:
        directory: Pasta da rodada (`matriz.csv`, `manifesto.json`, `heatmap.png`).
        manifest: O manifesto gravado.
        avisos: Trials censurados ou com qualidade de pose não suficiente (incluídos) e
            código sem commit limpo.
        excluidos: Trials fora da matriz, com o motivo.
        resumo: Linha de resumo (tamanho, método, N, janela e tempo).
    """

    directory: Path
    manifest: dict[str, Any]
    avisos: tuple[str, ...]
    excluidos: tuple[dict[str, Any], ...]
    resumo: str


def room_points(
    inputs: EventInputs, rotation_deg: float, window: TrialWindow, *, ponto: str
) -> np.ndarray:
    """Posições do ponto na janela, no referencial da sala; pose ausente fica NaN."""
    table = inputs.table
    t_s = table.column("t_s").to_numpy()
    valid = table.column(f"{ponto}_valido").to_numpy().astype(bool)
    x = np.where(valid, table.column(f"{ponto}_x_cm_image").to_numpy(), np.nan)
    y = np.where(valid, table.column(f"{ponto}_y_cm_image").to_numpy(), np.nan)
    inside = (t_s >= 0) & (t_s <= window.fim_s)
    x_room, y_room = positions_to_room(
        inputs.geometry, rotation_deg, x[inside], y[inside], cm_per_px=inputs.cm_per_px
    )
    return np.column_stack([x_room, y_room])


def _entry_event(conn, row: SimilarityTrial, inputs: EventInputs, rotation_deg: float):
    execucao_id = latest_entry_execution_id(conn, row.trial_id)
    if execucao_id is None:
        return TargetEvent.nao_avaliado(), None
    target = target_hole_for_trial(inputs.geometry, rotation_deg=rotation_deg)
    t_s = target_entry_time(
        conn, trial_id=row.trial_id, execucao_id=execucao_id, target_hole_number=target
    )
    event = TargetEvent.nao_ocorreu() if t_s is None else TargetEvent.ocorreu(t_s)
    return event, execucao_id


def _label(row: SimilarityTrial) -> str:
    animal = row.animal or f"exp{row.experiment_id}"
    return f"#{row.trial_id} {animal} d{row.sessao}t{row.trial_no_dia}"


def _package_version(name: str) -> str | None:
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def _trial_record(item: PreparedTrial, rotation_deg: float) -> dict[str, Any]:
    meta = read_metadata(item.inputs.table)
    valid = int(np.isfinite(item.points_room).all(axis=1).sum())
    return {
        "trial_id": item.row.trial_id,
        "rotulo": _label(item.row),
        "experiment_id": item.row.experiment_id,
        "animal": item.row.animal,
        "sessao": item.row.sessao,
        "trial_no_dia": item.row.trial_no_dia,
        "fase": item.row.fase,
        "maze_config_id": item.row.maze_config_id,
        "rotation_deg": rotation_deg,
        "cm_per_px": item.inputs.cm_per_px,
        "qualidade_pose": item.row.qualidade_pose or "nao_avaliada",
        "trajectory": str(item.inputs.trial.trajectory_path),
        "trajectory_sha256": item.inputs.trajectory_sha256,
        "trajectory_execucao_id": meta["execucao_id"],
        "entrada_execucao_id": item.entry_execucao_id,
        "janela_fim_s": item.window.fim_s,
        "janela_motivo": item.window.motivo,
        "censurado": item.window.censurado,
        "amostras_validas": valid,
        "amostras_na_janela": len(item.points_room),
        "comprimento_cm": path_length_cm(item.points_room),
    }


def _prepare(row, inputs, rotation, params, tempo_limite_s, conn, ponto):
    """Janela e pontos de um trial, ou o motivo da exclusão."""
    entry, entry_execucao = TargetEvent.nao_avaliado(), None
    if params.janela is Window.ATE_ENTRADA_ALVO:
        entry, entry_execucao = _entry_event(conn, row, inputs, rotation)
    window = resolve_window(params.janela, entry, tempo_limite_s=tempo_limite_s)
    if window is None:
        return None, (
            "entrada no alvo não avaliada: a janela termina em E e "
            "`barnes events enter` não foi executado neste trial"
        )
    points = room_points(inputs, rotation, window, ponto=ponto)
    if not np.isfinite(points).all(axis=1).any():
        return None, f"sem {ponto} válido na janela"
    return PreparedTrial(row, inputs, window, points, entry_execucao), None


def compute_similarity(
    *,
    experiment_id: int | None = None,
    trial_ids: list[int] | None = None,
    fase: str | None = None,
    saida: Path = Path("data/reports/similarity"),
    config: Path = DEFAULT_THRESHOLDS_PATH,
    dsn: str | None = None,
) -> SimilarityRun:
    """Matriz DTW entre trajetórias, no referencial da sala, sob demanda (US-24).

    Trials com qualidade de pose insuficiente, sem série válida ou sem a entrada no
    alvo avaliada (`events enter`) ficam fora, com o motivo no manifesto.

    Raises:
        ValueError: Conjunto com menos de 2 trials, ou menos de 2 comparáveis.
        MissingRotationError: Algum trial do conjunto sem rotação (recusa a rodada).
        MissingLongitudinalExtraError: O extra `longitudinal` não está instalado.
    """
    started_at = datetime.now(UTC)
    params = load_similarity_params(config)
    tempo_limite_s = load_time_limit(config)
    snapshot = thresholds_snapshot(config)
    ids = list(trial_ids) if trial_ids else None
    ponto = DEFAULT_DISTANCE_POINT

    with get_connection(dsn) as conn:
        rows = list_similarity_trials(conn, experiment_id=experiment_id, phase=fase, trial_ids=ids)
        if len(rows) < 2:
            raise ValueError(
                f"O conjunto tem {len(rows)} trial(s); a matriz precisa de ao menos 2."
            )
        # RN04: sem rotação de algum trial, a análise inteira é recusada.
        rotations = require_rotations({row.trial_id: row.rotation_deg for row in rows})

        prepared: list[PreparedTrial] = []
        excluded: list[dict[str, Any]] = []
        for row in rows:
            if row.qualidade_pose == POOR_QUALITY:
                excluded.append(
                    {
                        "trial_id": row.trial_id,
                        "motivo": "qualidade de pose insuficiente (US-10 RN06)",
                    }
                )
                continue
            try:
                inputs = load_trajectory_inputs(row.trial_id, dsn)
            except ValueError as exc:
                excluded.append({"trial_id": row.trial_id, "motivo": str(exc)})
                continue
            item, motivo = _prepare(
                row, inputs, rotations[row.trial_id], params, tempo_limite_s, conn, ponto
            )
            if item is None:
                excluded.append({"trial_id": row.trial_id, "motivo": motivo})
            else:
                prepared.append(item)

    if len(prepared) < 2:
        motivos = "; ".join(f"#{e['trial_id']}: {e['motivo']}" for e in excluded)
        raise ValueError(
            f"Só {len(prepared)} trial(s) comparável(is) depois das exclusões ({motivos}); a "
            "matriz precisa de ao menos 2."
        )

    clock = time.perf_counter()
    result = similarity_matrix([item.points_room for item in prepared], params)
    elapsed = time.perf_counter() - clock

    if file_sha256(Path(snapshot.path)) != snapshot.sha256:
        raise ValueError("O YAML mudou durante o cálculo; repita a rodada.")
    for item in prepared:
        if file_sha256(item.inputs.trial.trajectory_path) != item.inputs.trajectory_sha256:
            raise ValueError(
                f"A trajetória do trial #{item.row.trial_id} mudou durante o cálculo; repita a "
                "rodada."
            )

    git = GitState.from_record(git_revision_record(PACKAGE_DIR))
    selected = [item.row.trial_id for item in prepared]
    manifest = {
        "schema_version": 1,
        "comando": SIMILARITY_COMMAND,
        "criado_em": started_at.isoformat(),
        "unidade": "cm",
        "referencial": "sala",
        "ponto": ponto,
        "parametros": params.as_record(),
        "tempo_limite_s": tempo_limite_s,
        "filtro": {"experiment_id": experiment_id, "fase": fase, "trial_ids": ids},
        "n_trajetorias": len(prepared),
        "trial_ids": selected,
        "trials": [_trial_record(item, rotations[item.row.trial_id]) for item in prepared],
        "excluidos": excluded,
        "backend_dtw": result.backend,
        "tempo_calculo_s": elapsed,
        "versao_definicoes": snapshot.values.get("versao_definicoes"),
        "limiares": {"path": snapshot.path, "sha256": snapshot.sha256},
        "git": {"commit": git.commit, "dirty": git.dirty, "reproduzivel": git.reproducible},
        "pacotes": {name: _package_version(name) for name in ("barnes", "dtaidistance", "numpy")},
    }
    directory = export_similarity(
        Path(saida) / f"similarity-{uuid4().hex}",
        trial_ids=selected,
        labels=[_label(item.row) for item in prepared],
        distances=result.distancias,
        manifest=manifest,
    )

    avisos: list[str] = []
    for item in prepared:
        if item.window.censurado:
            avisos.append(
                f"Trial #{item.row.trial_id} censurado (sem entrada no alvo): comparado até o "
                f"tempo limite de {tempo_limite_s:g} s."
            )
        if item.row.qualidade_pose != "suficiente":
            avisos.append(
                f"Trial #{item.row.trial_id} com qualidade de pose "
                f"'{item.row.qualidade_pose or 'nao_avaliada'}' (incluído, marcado no manifesto)."
            )
    if not git.reproducible:
        avisos.append("Código sem commit limpo; estado registrado no manifesto.")
    resumo = (
        f"Matriz {len(prepared)}×{len(prepared)} ({params.metodo.value.upper()}, "
        f"N = {params.reamostragem_pontos}, janela {params.janela.value}) em {elapsed:.2f} s: "
        f"{directory}"
    )
    return SimilarityRun(directory, manifest, tuple(avisos), tuple(excluded), resumo)
