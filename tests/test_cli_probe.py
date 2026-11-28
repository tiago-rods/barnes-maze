"""`barnes probe analyze` (US-26) com séries reais do contrato e o banco simulado.

O treino tem a plataforma em repouso; o probe foi gravado com a plataforma rotacionada
60° e a câmera girada mais 20°, e a montagem do probe ainda marca o buraco 3 como alvo.
O palpite só sai certo no referencial da sala.
"""

from __future__ import annotations

import contextlib
import json
import math
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from barnes import cli, cli_probe
from barnes.cli_events import EventInputs
from barnes.db.hole_events import HoleEvent
from barnes.db.trials import StoredTrial
from barnes.events.entry import EntryEvent
from barnes.events.probe import HistoricalTarget, ProbeAnalysisError
from barnes.geometry.holes import generate_holes
from barnes.io.trim import interval_from_seconds
from barnes.pose.dataset import file_sha256
from barnes.pose.series import PoseFrames, build_series
from barnes.pose.trajectory import write_trajectory

runner = CliRunner()
REPO_CONFIG = Path(__file__).resolve().parents[1] / "configs" / "default.yaml"
FPS = 25.0
CM_PER_PX = 0.5
PROBE_ROTATION = 60.0
# Montagem do probe: buraco 0 em 80° na imagem (60° de rotação + 20° de câmera).
PROBE_GEOMETRY = generate_holes(
    center_x_px=200,
    center_y_px=200,
    platform_radius_px=150,
    hole_count=12,
    start_angle_deg=80.0,
    target_hole_number=3,
    hole_radius_px=6,
)
# Alvo do último treino: posição 90° na sala (buraco 3 com a plataforma em repouso).
HISTORICAL = HistoricalTarget(
    treino_trial_id=41,
    treino_maze_config_id=2,
    treino_rotation_deg=0.0,
    treino_buraco_platform=3,
    angulo_deg_room=90.0,
)


def _room_to_image_px(room_cm: np.ndarray) -> np.ndarray:
    theta = math.radians(PROBE_GEOMETRY.holes[0].angle_deg - PROBE_ROTATION)
    x = room_cm[:, 0] * math.cos(theta) - room_cm[:, 1] * math.sin(theta)
    y = room_cm[:, 0] * math.sin(theta) + room_cm[:, 1] * math.cos(theta)
    return np.column_stack(
        [x / CM_PER_PX + PROBE_GEOMETRY.center_x_px, y / CM_PER_PX + PROBE_GEOMETRY.center_y_px]
    )


def _inputs(tmp_path, trial_id: int, room_cm: np.ndarray, phase: str = "probe") -> EventInputs:
    center = _room_to_image_px(room_cm)
    n = len(center)
    nose = center + [4.0, 0.0]
    tail = center - [4.0, 0.0]
    interval = interval_from_seconds(0.0, (n - 1) / FPS, FPS, manually_adjusted=True)
    ones = np.ones(n)
    pose = PoseFrames(
        frames=np.arange(n),
        x_px={"focinho": nose[:, 0], "centro_corpo": center[:, 0], "base_cauda": tail[:, 0]},
        y_px={"focinho": nose[:, 1], "centro_corpo": center[:, 1], "base_cauda": tail[:, 1]},
        confidence={"focinho": ones, "centro_corpo": ones, "base_cauda": ones},
    )
    table = build_series(
        pose,
        trial_id=trial_id,
        execucao_id=200 + trial_id,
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
        7,
        400,
        400,
        interval,
        Path("v.mp4"),
        f"hash-{trial_id}",
        None,
        FPS,
        False,
        path,
        phase,
    )
    return EventInputs(stored, table, PROBE_GEOMETRY, CM_PER_PX, {}, {}, file_sha256(path), None)


def _route() -> np.ndarray:
    """Na sala: 2 s parado a 100° (quadrante-alvo), 2 s a 200° e 2 s a 300°."""
    angles = np.radians(
        np.concatenate([np.full(50, 100.0), np.full(50, 200.0), np.full(51, 300.0)])
    )
    return np.column_stack([60 * np.cos(angles), 60 * np.sin(angles)])


def _hole_event(trial_id: int, hole: int, t_s: float) -> HoleEvent:
    quadro = round(t_s * FPS)
    entry = EntryEvent(
        hole_number=hole,
        quadro=quadro,
        t_s=t_s,
        confirmed_at_s=t_s + 0.2,
        delta_latency=0.0,
        delta_distance_cm=0.0,
        total_latency=None,
        total_distance_cm=None,
        discovery_quadro=quadro,
        discovery_t_s=t_s,
        dwell_s=0.5,
        dwell_interpolado=False,
    )
    details = {**asdict(entry), "issues": []}
    return HoleEvent(
        1000 + hole, trial_id, 500 + hole, 77, "entrada", quadro, t_s, None, None, details
    )


@pytest.fixture
def fake(monkeypatch, tmp_path):
    state = {"checks": [], "rotation": PROBE_ROTATION, "history": HISTORICAL, "saved": []}
    trial_id = 50
    monkeypatch.setattr(
        cli_probe, "get_connection", lambda dsn=None: contextlib.nullcontext(object())
    )
    monkeypatch.setattr(
        cli_probe, "load_trajectory_inputs", lambda trial, dsn: _inputs(tmp_path, trial, _route())
    )

    def history(conn, trial):
        if isinstance(state["history"], Exception):
            raise state["history"]
        return state["history"]

    monkeypatch.setattr(cli_probe, "historical_target", history)
    monkeypatch.setattr(
        cli_probe, "get_trial_rotations", lambda conn, ids: {i: state["rotation"] for i in ids}
    )
    monkeypatch.setattr(cli_probe, "latest_entry_execution_id", lambda conn, trial: 77)
    monkeypatch.setattr(
        cli_probe,
        "list_hole_events",
        lambda conn, *, trial_id, execucao_id: [
            _hole_event(trial_id, hole, t) for hole, t in state["checks"]
        ],
    )
    monkeypatch.setattr(cli_probe, "record_processing_execution", lambda conn, **kw: 901)
    monkeypatch.setattr(
        cli_probe,
        "insert_probe_result",
        lambda conn, trial, *, execucao_id, result, calculated_at: state["saved"].append(
            (trial, execucao_id, result)
        ),
    )
    return state, trial_id, tmp_path


def _analyze(trial_id, tmp_path):
    return runner.invoke(
        cli.app,
        [
            "probe",
            "analyze",
            "--trial",
            str(trial_id),
            "--config",
            str(REPO_CONFIG),
            "--out",
            str(tmp_path / "out"),
        ],
    )


def test_scenario_1_correct_guess_in_the_room_frame(fake):
    state, trial_id, tmp_path = fake
    # No probe, o buraco k fica em 30k + 60° na sala: o alvo histórico (90°) é o buraco 1.
    state["checks"] = [(1, 0.5), (6, 2.5)]
    result = _analyze(trial_id, tmp_path)
    assert result.exit_code == 0, result.output
    (saved_trial, execucao_id, probe) = state["saved"][0]
    assert (saved_trial, execucao_id) == (trial_id, 901)
    assert probe.palpite.alvo_buraco_platform == 1
    assert probe.palpite.primary_guess_buraco_platform == 1
    assert probe.palpite.primary_guess_angulo_deg_room == pytest.approx(90.0)
    assert probe.palpite.correct_guess is True
    assert probe.alvo.treino_trial_id == 41
    payload = json.loads(result.stdout)
    assert payload["primary_guess"]["correct_guess"] is True
    (artifact,) = (tmp_path / "out").glob("probe-*/probe.json")
    record = json.loads(artifact.read_text(encoding="utf-8"))
    assert record["referencial"] == "sala"
    assert record["rotation_deg_probe"] == PROBE_ROTATION
    # O "alvo" marcado na montagem do probe (buraco 3) não é usado, e isso é avisado.
    assert any("buraco [3]" in aviso for aviso in record["avisos"])


def test_scenario_2_wrong_guess_on_the_probe_marked_target(fake):
    state, trial_id, tmp_path = fake
    state["checks"] = [(3, 0.5), (1, 2.5)]
    result = _analyze(trial_id, tmp_path)
    assert result.exit_code == 0, result.output
    probe = state["saved"][0][2]
    assert probe.palpite.primary_guess_buraco_platform == 3
    assert probe.palpite.primary_guess_angulo_deg_room == pytest.approx(150.0)
    assert probe.palpite.correct_guess is False


def test_scenario_4_time_in_the_target_quadrant(fake):
    state, trial_id, tmp_path = fake
    state["checks"] = [(1, 0.5), (2, 1.0), (6, 2.5)]
    assert _analyze(trial_id, tmp_path).exit_code == 0
    probe = state["saved"][0][2]
    # 50 de 151 amostras a 100° (dentro do quadrante de 45° a 135°).
    assert probe.regiao.tempo_regiao_s == pytest.approx(50 / FPS)
    assert probe.regiao.fracao_regiao == pytest.approx(50 / 151)
    assert probe.regiao.quadrantes_s["alvo"] == pytest.approx(50 / FPS)
    # Buraco 1 = 90° e buraco 2 = 120° (dentro); buraco 6 = 240° (fora).
    assert (probe.checagens_regiao, probe.checagens_total) == (2, 3)


def test_without_previous_training_nothing_is_saved(fake):
    state, trial_id, tmp_path = fake
    state["history"] = ProbeAnalysisError("o animal não tem trial de treino (acquisition)")
    result = _analyze(trial_id, tmp_path)
    assert result.exit_code == 1
    assert "não tem trial de treino" in result.output
    assert state["saved"] == []


def test_probe_without_rotation_is_refused(fake):
    state, trial_id, tmp_path = fake
    state["rotation"] = None
    result = _analyze(trial_id, tmp_path)
    assert result.exit_code == 1
    assert "set-rotation" in result.output
    assert state["saved"] == []


def test_training_trial_is_refused(fake, monkeypatch):
    state, trial_id, tmp_path = fake
    monkeypatch.setattr(
        cli_probe,
        "load_trajectory_inputs",
        lambda trial, dsn: _inputs(tmp_path, trial, _route(), phase="acquisition"),
    )
    result = _analyze(trial_id, tmp_path)
    assert result.exit_code == 1
    assert "não 'probe'" in result.output
    assert state["saved"] == []
