"""`barnes longitudinal similarity` (US-24) com o banco simulado e séries sintéticas reais.

As trajetórias passam pelo contrato da US-09 (`build_series` + `write_trajectory`), e
só as consultas ao banco são substituídas: conjunto de trials, execução de eventos e
instante E.
"""

from __future__ import annotations

import contextlib
import csv
import importlib.util
import json
import math
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from barnes import cli, cli_longitudinal
from barnes.cli_events import EventInputs
from barnes.db.longitudinal import SimilarityTrial
from barnes.db.trials import StoredTrial
from barnes.geometry.holes import generate_holes
from barnes.io.trim import interval_from_seconds
from barnes.longitudinal import run as similarity_run
from barnes.pose.dataset import file_sha256
from barnes.pose.series import PoseFrames, build_series
from barnes.pose.trajectory import write_trajectory

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("dtaidistance") is None,
    reason="extra 'longitudinal' (dtaidistance) não instalado",
)

runner = CliRunner()
REPO_CONFIG = Path(__file__).resolve().parents[2] / "configs" / "default.yaml"
FPS = 25.0
CM_PER_PX = 0.5
NOSE_PX = 4.0


def _geometry(start_angle_deg: float, center=(200.0, 150.0)):
    return generate_holes(
        center_x_px=center[0],
        center_y_px=center[1],
        platform_radius_px=120.0,
        hole_count=12,
        start_angle_deg=start_angle_deg,
        target_hole_number=3,
        hole_radius_px=6.0,
    )


def _room_route(after_entry: int = 0) -> np.ndarray:
    """Rota na sala (cm): sai do centro, vai à borda e contorna; E no quadro 50."""
    out = np.column_stack([np.linspace(0.0, 50.0, 26), np.linspace(0.0, 10.0, 26)])
    angles = np.linspace(math.atan2(10.0, 50.0), 1.5, 25)
    radius = math.hypot(50.0, 10.0)
    arc = np.column_stack([radius * np.cos(angles), radius * np.sin(angles)])
    route = np.vstack([out, arc])  # 51 quadros: 0..50, E em t = 2,0 s
    if after_entry:
        tail = route[-1] + np.column_stack([np.zeros(after_entry), -np.arange(1, after_entry + 1)])
        route = np.vstack([route, tail])
    return route


def _to_image_px(geometry, rotation_deg: float, room_cm: np.ndarray) -> np.ndarray:
    """Inversa de `positions_to_room`: o que a câmera desta montagem veria, em pixels."""
    theta = math.radians(geometry.holes[0].angle_deg - rotation_deg)
    x = room_cm[:, 0] * math.cos(theta) - room_cm[:, 1] * math.sin(theta)
    y = room_cm[:, 0] * math.sin(theta) + room_cm[:, 1] * math.cos(theta)
    return np.column_stack(
        [x / CM_PER_PX + geometry.center_x_px, y / CM_PER_PX + geometry.center_y_px]
    )


def _inputs(tmp_path, trial_id: int, geometry, rotation_deg: float, room_cm) -> EventInputs:
    center_px = _to_image_px(geometry, rotation_deg, room_cm)
    n = len(center_px)
    heading = np.arctan2(np.gradient(center_px[:, 1]), np.gradient(center_px[:, 0]))
    nose = center_px + NOSE_PX * np.column_stack([np.cos(heading), np.sin(heading)])
    tail = center_px - NOSE_PX * np.column_stack([np.cos(heading), np.sin(heading)])
    frames = np.arange(n)
    interval = interval_from_seconds(0.0, (n - 1) / FPS, FPS, manually_adjusted=True)
    conf = np.ones(n)
    pose = PoseFrames(
        frames=frames,
        x_px={"focinho": nose[:, 0], "centro_corpo": center_px[:, 0], "base_cauda": tail[:, 0]},
        y_px={"focinho": nose[:, 1], "centro_corpo": center_px[:, 1], "base_cauda": tail[:, 1]},
        confidence={"focinho": conf, "centro_corpo": conf, "base_cauda": conf},
    )
    table = build_series(
        pose,
        trial_id=trial_id,
        execucao_id=100 + trial_id,
        expected_frames=(0, n - 1),
        fps=FPS,
        interval=interval,
        fps_variable=False,
        cm_per_px=CM_PER_PX,
        content_hash=f"hash-{trial_id}",
        model_id="synthetic",
        generated_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    path = write_trajectory(table, tmp_path / f"trial_{trial_id}.parquet")
    stored = StoredTrial(
        trial_id,
        1,
        640,
        480,
        interval,
        Path("video.mp4"),
        f"hash-{trial_id}",
        None,
        FPS,
        False,
        path,
    )
    return EventInputs(stored, table, geometry, CM_PER_PX, {}, {}, file_sha256(path), None)


def _row(trial_id: int, *, rotation=0.0, quality="suficiente", day=1) -> SimilarityTrial:
    return SimilarityTrial(
        trial_id, 9, "rato-9", day, trial_id, "acquisition", 1, rotation, quality
    )


@pytest.fixture
def fake_db(monkeypatch, tmp_path):
    """Banco simulado: o teste preenche `rows`, `inputs`, `executions` e `entries`."""
    state = {"rows": [], "inputs": {}, "executions": {}, "entries": {}}
    monkeypatch.setattr(
        similarity_run, "get_connection", lambda dsn=None: contextlib.nullcontext(object())
    )
    monkeypatch.setattr(
        similarity_run, "list_similarity_trials", lambda conn, **kw: list(state["rows"])
    )

    def load(trial_id, dsn):
        value = state["inputs"][trial_id]
        if isinstance(value, Exception):
            raise value
        return value

    monkeypatch.setattr(similarity_run, "load_trajectory_inputs", load)
    monkeypatch.setattr(
        similarity_run,
        "latest_entry_execution_id",
        lambda conn, trial_id: state["executions"].get(trial_id),
    )
    monkeypatch.setattr(
        similarity_run,
        "target_entry_time",
        lambda conn, *, trial_id, execucao_id, target_hole_number: state["entries"].get(trial_id),
    )
    return state


def _run(tmp_path, *extra):
    out = tmp_path / "saida"
    result = runner.invoke(
        cli.app,
        [
            "longitudinal",
            "similarity",
            "--experiment-id",
            "9",
            "--saida",
            str(out),
            "--config",
            str(REPO_CONFIG),
            *extra,
        ],
    )
    return result, out


def _read_outputs(out: Path):
    (directory,) = out.iterdir()
    manifest = json.loads((directory / "manifesto.json").read_text(encoding="utf-8"))
    with (directory / "matriz.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream))
    matrix = np.array([[float(v) for v in row[1:]] for row in rows[1:]])
    return directory, manifest, rows, matrix


def test_matrix_manifest_and_heatmap_with_room_frame_window_and_exclusions(tmp_path, fake_db):
    geometry_a = _geometry(0.0)
    # Plataforma rotacionada 30° (montagem marcada nessa pose) e câmera deslocada.
    geometry_b = _geometry(30.0, center=(260.0, 190.0))
    route = _room_route(after_entry=0)
    # Trial 1 continua depois de E: a janela corta o resto, então ele fica igual ao 2.
    fake_db["rows"] = [
        _row(1),
        _row(2, rotation=30.0, day=2),
        _row(3, day=3),
        _row(4, quality="insuficiente", day=3),
        _row(5, day=4),
        _row(6, quality="revisao_pendente", day=4),
    ]
    fake_db["inputs"] = {
        1: _inputs(tmp_path, 1, geometry_a, 0.0, _room_route(after_entry=40)),
        2: _inputs(tmp_path, 2, geometry_b, 30.0, route),
        3: _inputs(tmp_path, 3, geometry_a, 0.0, route[::-1].copy()),
        5: _inputs(tmp_path, 5, geometry_a, 0.0, route),
        6: _inputs(tmp_path, 6, geometry_a, 0.0, route + [0.0, 3.0]),
    }
    fake_db["executions"] = {1: 11, 2: 12, 3: 13, 6: 16}  # trial 5: events enter não rodou
    fake_db["entries"] = {1: 2.0, 2: 2.0, 6: 2.0}  # trial 3: sem entrada → censurado

    result, out = _run(tmp_path)
    assert result.exit_code == 0, result.output
    directory, manifest, rows, matrix = _read_outputs(out)

    assert rows[0] == ["trial_id", "1", "2", "3", "6"]
    np.testing.assert_array_equal(matrix, matrix.T)
    np.testing.assert_array_equal(np.diag(matrix), np.zeros(4))
    # Mesma rota na sala, com rotação e câmera diferentes, e trecho depois de E cortado.
    assert matrix[0, 1] == pytest.approx(0.0, abs=1e-6)
    assert matrix[0, 2] > 10 * matrix[0, 3] > 0  # invertida longe; deslocada 3 cm perto
    assert (directory / "heatmap.png").stat().st_size > 0

    assert manifest["parametros"] == {
        "metodo": "dtw",
        "reamostragem_pontos": 100,
        "janela": "ate_entrada_alvo",
        "banda_sakoe_chiba": None,
    }
    assert manifest["trial_ids"] == [1, 2, 3, 6]
    assert manifest["referencial"] == "sala"
    assert manifest["versao_definicoes"] == "decisoes-equipe-2026-11-12-sem-G3"
    assert manifest["backend_dtw"] in {"c", "python"}
    assert set(manifest["git"]) == {"commit", "dirty", "reproduzivel"}
    by_id = {t["trial_id"]: t for t in manifest["trials"]}
    assert by_id[1]["janela_fim_s"] == pytest.approx(2.0)
    assert by_id[1]["amostras_na_janela"] == 51
    assert by_id[1]["censurado"] is False
    assert by_id[3]["censurado"] is True
    assert by_id[3]["janela_motivo"] == "censurado_tempo_limite"
    assert by_id[2]["rotation_deg"] == 30.0
    assert by_id[2]["trajectory_sha256"] == fake_db["inputs"][2].trajectory_sha256
    assert by_id[6]["qualidade_pose"] == "revisao_pendente"
    excluded = {e["trial_id"]: e["motivo"] for e in manifest["excluidos"]}
    assert "insuficiente" in excluded[4]
    assert "events enter" in excluded[5]
    assert "censurado" in result.output
    assert "Excluído: trial #4" in result.output


def test_missing_rotation_refuses_the_whole_analysis(tmp_path, fake_db):
    fake_db["rows"] = [_row(1), _row(7, rotation=None), _row(8, rotation=None)]
    result, out = _run(tmp_path)
    assert result.exit_code == 1
    assert "#7, #8" in result.output
    assert "set-rotation" in result.output
    assert not out.exists()


def test_invalid_series_is_excluded_and_too_few_trials_fail(tmp_path, fake_db):
    geometry = _geometry(0.0)
    fake_db["rows"] = [_row(1), _row(2)]
    fake_db["inputs"] = {
        1: _inputs(tmp_path, 1, geometry, 0.0, _room_route()),
        2: ValueError("Trial #2: gere a série com `barnes pose series` primeiro."),
    }
    fake_db["executions"] = {1: 11}
    fake_db["entries"] = {1: 2.0}
    result, out = _run(tmp_path)
    assert result.exit_code == 1
    assert "Só 1 trial(s) comparável(is)" in result.output
    assert "pose series" in result.output
    assert not out.exists()


def test_trial_ids_option_is_parsed_and_validated():
    assert cli_longitudinal.parse_trial_ids("3, 5,8") == [3, 5, 8]
    assert cli_longitudinal.parse_trial_ids(" ") is None
    with pytest.raises(ValueError, match="vírgula"):
        cli_longitudinal.parse_trial_ids("3;5")
    with pytest.raises(ValueError, match="repetidos"):
        cli_longitudinal.parse_trial_ids("3,3")
