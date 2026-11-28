"""US-26 Cenário 3 (RN05): o job web `trial_metrics` não gera métricas de treino num probe.

Antes da US-26 o job gravava latência, erros e estratégia em qualquer fase. Agora a
fase decide (`barnes.metrics.phase`): o probe ganha só distância/velocidade e a
análise do probe; o treino segue pelo mesmo caminho de antes.
"""

from __future__ import annotations

import contextlib
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))  # `web/` fica fora de `src/`

pytest.importorskip("rq")

from barnes.cli_events import EventInputs
from barnes.db.trials import StoredTrial
from barnes.events.probe import (
    HistoricalTarget,
    ProbeAnalysisError,
    ProbeParams,
    analyze_probe,
)
from barnes.geometry.holes import generate_holes
from barnes.io.trim import interval_from_seconds
from barnes.metrics.phase import TrainingMetricOnProbeError
from barnes.pose.dataset import file_sha256
from barnes.pose.series import PoseFrames, build_series
from barnes.pose.trajectory import write_trajectory
from web.backend.app.jobs import strategy_jobs
from web.backend.app.jobs import trial_metrics_jobs as job

CONFIG = ROOT / "configs" / "default.yaml"
GEOMETRY = generate_holes(
    center_x_px=200,
    center_y_px=200,
    platform_radius_px=150,
    hole_count=12,
    start_angle_deg=0.0,
    target_hole_number=3,
    hole_radius_px=6,
)
TRAINING_FIELDS = job.TRAINING_FIELDS


def _inputs(tmp_path, phase: str) -> EventInputs:
    n = 100
    x = np.linspace(200, 320, n)
    y = np.full(n, 200.0)
    interval = interval_from_seconds(0.0, (n - 1) / 25.0, 25.0, manually_adjusted=True)
    ones = np.ones(n)
    pose = PoseFrames(
        frames=np.arange(n),
        x_px={"focinho": x + 4, "centro_corpo": x, "base_cauda": x - 4},
        y_px={"focinho": y, "centro_corpo": y, "base_cauda": y},
        confidence={"focinho": ones, "centro_corpo": ones, "base_cauda": ones},
    )
    table = build_series(
        pose,
        trial_id=5,
        execucao_id=55,
        expected_frames=(0, n - 1),
        fps=25.0,
        interval=interval,
        fps_variable=False,
        cm_per_px=0.5,
        content_hash="h5",
        model_id="synthetic",
        generated_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    path = write_trajectory(table, tmp_path / f"trial_5_{phase}.parquet")
    stored = StoredTrial(
        5, 1, 400, 400, interval, Path("v.mp4"), "h5", None, 25.0, False, path, phase
    )
    return EventInputs(stored, table, GEOMETRY, 0.5, {}, {}, file_sha256(path), None)


def _probe_computation(inputs):
    target = HistoricalTarget(9, 1, 0.0, 3, 90.0)
    result = analyze_probe(
        sequence=(),
        t_s=np.arange(10) / 25.0,
        x_cm_room=np.full(10, 0.0),
        y_cm_room=np.full(10, 60.0),
        target=target,
        target_hole_platform=3,
        params=ProbeParams("quadrante", 90),
    )
    return SimpleNamespace(
        result=result,
        sequence=(),
        entry_execucao_id=77,
        avisos=(),
        as_record=lambda: result.as_record(),
    )


@pytest.fixture
def harness(monkeypatch, tmp_path):
    calls = {"trial_result": None, "probe_result": None, "probe_called": 0, "training_called": 0}
    monkeypatch.setattr(job, "get_current_job", lambda: SimpleNamespace(id="rq-1"))
    monkeypatch.setattr(job, "get_connection", lambda dsn=None: contextlib.nullcontext(object()))
    for name in ("mark_started", "mark_failed"):
        monkeypatch.setattr(job, name, lambda *a, **k: None)
    monkeypatch.setattr(job, "mark_finished", lambda *a, **k: None)
    monkeypatch.setattr(job, "record_processing_execution", lambda conn, **kw: 321)

    def trial_result(conn, trial_id, **kwargs):
        calls["trial_result"] = kwargs

    def probe_result(conn, trial_id, **kwargs):
        calls["probe_result"] = kwargs

    monkeypatch.setattr(job, "insert_trial_result", trial_result)
    monkeypatch.setattr(job, "insert_probe_result", probe_result)

    def forbidden(*args, **kwargs):
        raise AssertionError("métrica de treino calculada num probe")

    def run(phase, *, probe=None):
        inputs = _inputs(tmp_path, phase)
        monkeypatch.setattr(job, "load_trajectory_inputs", lambda trial, dsn: inputs)
        if phase == "probe":
            monkeypatch.setattr(job, "compute_strategy_core", forbidden)
            monkeypatch.setattr(job, "_detect", forbidden)
            monkeypatch.setattr(job, "compute_target_latencies", forbidden)
            monkeypatch.setattr(job, "compute_trial_route_efficiency", forbidden)

        def fake_probe(trial_id, dsn, config_path, *, inputs):
            calls["probe_called"] += 1
            if isinstance(probe, Exception):
                raise probe
            return _probe_computation(inputs)

        monkeypatch.setattr(job, "compute_probe", fake_probe)
        return job.run_trial_metrics(
            trial_id=5, config=str(CONFIG), out_dir=str(tmp_path / "metrics")
        )

    return calls, run, monkeypatch


def test_scenario_3_probe_gets_no_training_metrics(harness):
    calls, run, _ = harness
    summary = run("probe")
    stored = calls["trial_result"]
    for field in TRAINING_FIELDS:
        assert stored[field] is None, field
    assert stored["route_efficiency"] is None
    assert stored["distance_cm"] == pytest.approx(60.0)  # US-18 vale em qualquer fase
    assert calls["probe_called"] == 1
    assert calls["probe_result"]["execucao_id"] == 321
    assert summary["fase"] == "probe"
    assert summary["primary_latency_s"] is None


def test_probe_without_basis_still_records_distance_and_the_reason(harness, tmp_path):
    calls, run, _ = harness
    run("probe", probe=ProbeAnalysisError("sem treino anterior"))
    assert calls["probe_result"] is None
    assert calls["trial_result"]["distance_cm"] == pytest.approx(60.0)
    report = next((tmp_path / "metrics").glob("*/metricas.json")).read_text(encoding="utf-8")
    assert "sem treino anterior" in report
    assert '"disponivel": false' in report


def test_acquisition_keeps_the_training_path(harness):
    calls, run, monkeypatch = harness

    def training(inputs, trial_id, dsn, config_path):
        calls["training_called"] += 1
        fields = dict.fromkeys(TRAINING_FIELDS)
        fields.update(primary_latency_s=3.3, primary_event=True, total_errors=1)
        return {"fase": "acquisition", "probe": None}, [], fields, 12, None

    monkeypatch.setattr(job, "_training_metrics", training)
    summary = run("acquisition")
    assert calls["training_called"] == 1
    assert calls["probe_called"] == 0
    assert calls["probe_result"] is None
    assert calls["trial_result"]["primary_latency_s"] == pytest.approx(3.3)
    assert calls["trial_result"]["total_errors"] == 1
    assert summary["fase"] == "acquisition"


def test_strategy_classification_refuses_a_probe(tmp_path):
    with pytest.raises(TrainingMetricOnProbeError, match="estratégia"):
        strategy_jobs.compute_strategy_core(_inputs(tmp_path, "probe"), 5, None, CONFIG)
