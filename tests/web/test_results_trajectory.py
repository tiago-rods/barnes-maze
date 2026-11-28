"""Tela de resultados: a série só é desenhada se for deste trial (vídeo e escala)."""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))  # `web/` fica fora de `src/`

from barnes.io.trim import interval_from_seconds
from barnes.pose.series import PoseFrames, build_series
from barnes.pose.trajectory import identity_mismatch, read_metadata, write_trajectory
from web.backend.app.routers.results import _trajectory_px

FRONT = ROOT / "web" / "frontend" / "src"


def _series(tmp_path, *, trial_id=3, content_hash="hash-do-video", cm_per_px=0.5):
    n = 50
    x = np.linspace(200, 320, n)
    y = np.full(n, 210.0)
    ones = np.ones(n)
    pose = PoseFrames(
        frames=np.arange(n),
        x_px={"focinho": x + 4, "centro_corpo": x, "base_cauda": x - 4},
        y_px={"focinho": y, "centro_corpo": y, "base_cauda": y},
        confidence={"focinho": ones, "centro_corpo": ones, "base_cauda": ones},
    )
    table = build_series(
        pose,
        trial_id=trial_id,
        execucao_id=7,
        expected_frames=(0, n - 1),
        fps=25.0,
        interval=interval_from_seconds(0.0, (n - 1) / 25.0, 25.0, manually_adjusted=True),
        fps_variable=False,
        cm_per_px=cm_per_px,
        content_hash=content_hash,
        model_id="synthetic",
        generated_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    return write_trajectory(table, tmp_path / f"trial_{trial_id}.parquet")


def test_matching_series_is_drawn_in_image_pixels(tmp_path):
    path = _series(tmp_path)
    points, warning = _trajectory_px(path, 0.5, trial_id=3, content_hash="hash-do-video")
    assert warning is None
    xs = [p["x_px"] for p in points if p["x_px"] is not None]
    assert min(xs) == pytest.approx(200.0)
    assert max(xs) == pytest.approx(320.0)


@pytest.mark.parametrize(
    ("kwargs", "trecho"),
    [
        ({"trial_id": 4, "content_hash": "hash-do-video"}, "trial #3"),
        ({"trial_id": 3, "content_hash": "outro-video"}, "outro vídeo"),
    ],
)
def test_series_of_another_trial_or_video_is_not_drawn(tmp_path, kwargs, trecho):
    """O caso do bug: `trial_3.parquet` sobrescrito por um banco descartável."""
    path = _series(tmp_path)
    points, warning = _trajectory_px(path, 0.5, **kwargs)
    assert points is None
    assert trecho in warning
    assert "Gere a série de pose" in warning


def test_series_with_another_scale_is_not_drawn(tmp_path):
    path = _series(tmp_path, cm_per_px=0.2)
    points, warning = _trajectory_px(path, 0.0582, trial_id=3, content_hash="hash-do-video")
    assert points is None
    assert "escala" in warning


def test_identity_mismatch_rejects_non_numeric_scale(tmp_path):
    from barnes.pose.trajectory import read_trajectory

    meta = read_metadata(read_trajectory(_series(tmp_path)))
    assert identity_mismatch(meta, trial_id=3, content_hash="hash-do-video", cm_per_px=0.5) is None
    meta["cm_per_px"] = True
    assert identity_mismatch(meta, trial_id=3, content_hash="hash-do-video", cm_per_px=1.0)


def test_frame_wrapper_does_not_stretch_in_flex_column():
    """O overlay SVG cobre o wrapper; se o wrapper esticar além da imagem (flex em
    coluna), o desenho fica centralizado e deslocado para a direita da plataforma."""
    source = (FRONT / "components" / "canvas" / "FrameCanvas.tsx").read_text(encoding="utf-8")
    assert "relative inline-block self-start" in source
