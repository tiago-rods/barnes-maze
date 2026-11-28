"""Similaridade de trajetórias (US-24): cálculo puro, trajetórias sintéticas conhecidas."""

from __future__ import annotations

import builtins
import importlib.util
import time
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest

from barnes.longitudinal import similarity as sim
from barnes.longitudinal.similarity import (
    MissingLongitudinalExtraError,
    SimilarityConfigError,
    SimilarityParams,
    Window,
    load_similarity_params,
    path_length_cm,
    resample_by_arc_length,
    resolve_window,
    similarity_matrix,
)
from barnes.metrics.latency import TargetEvent, travelled_distance_cm

requires_dtw = pytest.mark.skipif(
    importlib.util.find_spec("dtaidistance") is None,
    reason="extra 'longitudinal' (dtaidistance) não instalado",
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PARAMS = SimilarityParams(metodo="dtw", reamostragem_pontos=100, janela="ate_entrada_alvo")


def _route(n: int = 200) -> np.ndarray:
    """Do centro até a borda e meia volta pela borda (cm, referencial da sala)."""
    out = np.column_stack([np.linspace(0.0, 40.0, n // 2), np.zeros(n // 2)])
    angles = np.linspace(0.0, np.pi, n - n // 2)
    arc = np.column_stack([40.0 * np.cos(angles), 40.0 * np.sin(angles)])
    return np.vstack([out, arc])


def _distance(a: np.ndarray, b: np.ndarray, params: SimilarityParams = PARAMS) -> float:
    return float(similarity_matrix([a, b], params).distancias[0, 1])


# --- Trajetórias conhecidas (SCRUM-279) ---------------------------------------------------


@requires_dtw
def test_identical_trajectories_have_distance_zero():
    route = _route()
    assert _distance(route, route.copy()) == pytest.approx(0.0, abs=1e-9)


@requires_dtw
def test_shifted_trajectories_grow_monotonically_with_the_shift():
    route = _route()
    shifts = [0.0, 1.0, 2.5, 5.0, 10.0, 20.0]
    distances = [_distance(route, route + [0.0, shift]) for shift in shifts]
    assert distances[0] == pytest.approx(0.0, abs=1e-9)
    assert all(b > a for a, b in pairwise(distances))


@requires_dtw
def test_reversed_trajectory_is_far():
    route = _route()
    reversed_distance = _distance(route, route[::-1])
    small_shift = _distance(route, route + [0.0, 2.5])
    assert reversed_distance > 10 * small_shift


@requires_dtw
def test_different_numbers_of_points_are_resampled_to_the_same_n():
    dense = _route(800)
    sparse = _route(60)
    assert resample_by_arc_length(dense, 100).shape == (100, 2)
    assert resample_by_arc_length(sparse, 100).shape == (100, 2)
    result = similarity_matrix([dense, sparse], PARAMS)
    assert result.reamostradas.shape == (2, 100, 2)
    # A mesma rota, só amostrada com densidade diferente: distância pequena.
    assert result.distancias[0, 1] < 0.05 * _distance(dense, dense[::-1])


@requires_dtw
def test_matrix_is_symmetric_with_zero_diagonal():
    route = _route()
    rng = np.random.default_rng(1)
    trajectories = [route + rng.normal(0, 2, size=route.shape) for _ in range(6)]
    distances = similarity_matrix(trajectories, PARAMS).distancias
    assert distances.shape == (6, 6)
    np.testing.assert_array_equal(distances, distances.T)
    np.testing.assert_array_equal(np.diag(distances), np.zeros(6))
    assert (distances[np.triu_indices(6, 1)] > 0).all()


# --- Reamostragem (SCRUM-275) -------------------------------------------------------------


def test_resampling_spaces_points_evenly_along_the_path():
    line = np.column_stack([np.array([0.0, 1.0, 9.0, 10.0]), np.zeros(4)])
    out = resample_by_arc_length(line, 11)
    np.testing.assert_allclose(out[:, 0], np.arange(11.0))
    np.testing.assert_allclose(out[:, 1], 0.0)


def test_gaps_are_bridged_in_a_straight_line_not_forward_filled():
    # Caminho em L com a pose ausente no canto: a reamostragem liga (10, 0) a (10, 10)
    # pela corda, sem repetir a última posição válida durante a lacuna.
    points = np.array(
        [[0.0, 0.0], [5.0, 0.0], [np.nan, np.nan], [np.nan, np.nan], [10.0, 5.0], [10.0, 10.0]]
    )
    out = resample_by_arc_length(points, 50)
    valid = points[np.isfinite(points).all(axis=1)]
    _, counts = np.unique(out, axis=0, return_counts=True)
    assert counts.max() == 1  # nenhum ponto repetido (ffill repetiria (5, 0))
    on_bridge = (out[:, 0] > 5.0) & (out[:, 0] < 10.0)
    np.testing.assert_allclose(out[on_bridge, 1], out[on_bridge, 0] - 5.0, atol=1e-9)
    np.testing.assert_allclose(out[0], valid[0])
    np.testing.assert_allclose(out[-1], valid[-1])


def test_path_length_matches_the_travelled_distance_of_us16():
    rng = np.random.default_rng(3)
    points = np.cumsum(rng.normal(size=(300, 2)), axis=0)
    valid = rng.random(300) > 0.2
    t_s = np.arange(300) * 0.04
    x = np.where(valid, points[:, 0], np.nan)
    y = np.where(valid, points[:, 1], np.nan)
    expected = travelled_distance_cm(t_s, x, y, valid, until_s=float(t_s[-1]))
    assert path_length_cm(np.column_stack([x, y])) == pytest.approx(expected)


def test_stationary_animal_resamples_to_repeated_position():
    out = resample_by_arc_length(np.array([[3.0, 4.0], [3.0, 4.0], [np.nan, np.nan]]), 5)
    np.testing.assert_array_equal(out, np.tile([3.0, 4.0], (5, 1)))


def test_no_valid_sample_is_refused():
    with pytest.raises(ValueError, match="nenhuma amostra válida"):
        resample_by_arc_length(np.full((4, 2), np.nan), 10)


@pytest.mark.parametrize("n", [0, 1, 2.5, True])
def test_invalid_n_is_refused(n):
    with pytest.raises(ValueError):
        resample_by_arc_length(_route(), n)


def test_matrix_needs_two_trajectories():
    with pytest.raises(ValueError, match="duas trajetórias"):
        similarity_matrix([_route()], PARAMS)


@requires_dtw
def test_sakoe_chiba_band_constrains_the_alignment():
    route = _route()
    delayed = np.vstack([np.repeat(route[:1], 60, axis=0), route])
    free = _distance(route, delayed)
    banded = _distance(
        route,
        delayed,
        SimilarityParams(
            metodo="dtw", reamostragem_pontos=100, janela="ate_entrada_alvo", banda_sakoe_chiba=1
        ),
    )
    assert banded >= free


# --- Extra ausente ------------------------------------------------------------------------


def test_missing_extra_gives_a_clear_message(monkeypatch):
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name.startswith("dtaidistance"):
            raise ImportError("No module named 'dtaidistance'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(MissingLongitudinalExtraError, match="--extra longitudinal") as info:
        similarity_matrix([_route(), _route()], PARAMS)
    assert "--extra anotacao" in str(info.value)


# --- Janela (decisão da equipe) -----------------------------------------------------------


def test_window_ends_at_target_entry():
    window = resolve_window(Window.ATE_ENTRADA_ALVO, TargetEvent.ocorreu(42.0), tempo_limite_s=180)
    assert (window.fim_s, window.censurado, window.motivo) == (42.0, False, "entrada_alvo")


@pytest.mark.parametrize("entry", [TargetEvent.nao_ocorreu(), TargetEvent.ocorreu(200.0)])
def test_censored_trial_goes_to_the_time_limit_and_is_marked(entry):
    window = resolve_window(Window.ATE_ENTRADA_ALVO, entry, tempo_limite_s=180)
    assert (window.fim_s, window.censurado, window.motivo) == (
        180.0,
        True,
        "censurado_tempo_limite",
    )


def test_entry_not_evaluated_has_no_window():
    assert (
        resolve_window(Window.ATE_ENTRADA_ALVO, TargetEvent.nao_avaliado(), tempo_limite_s=180)
        is None
    )


def test_whole_trial_window_ignores_the_entry():
    window = resolve_window(Window.TRIAL_INTEIRO, TargetEvent.nao_avaliado(), tempo_limite_s=180)
    assert (window.fim_s, window.censurado) == (180.0, False)


# --- Configuração -------------------------------------------------------------------------


def test_production_config_has_the_team_parameters():
    params = load_similarity_params(REPO_ROOT / "configs" / "default.yaml")
    assert params.as_record() == {
        "metodo": "dtw",
        "reamostragem_pontos": 100,
        "janela": "ate_entrada_alvo",
        "banda_sakoe_chiba": None,
    }


def _config(tmp_path, body: str) -> Path:
    path = tmp_path / "default.yaml"
    path.write_text(body, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("body", "match"),
    [
        ("outra: 1\n", "ausente"),
        (
            "longitudinal:\n  metodo: null\n  reamostragem_pontos: 100\n  janela: trial_inteiro\n",
            "vazio",
        ),
        (
            "longitudinal:\n  metodo: frechet\n  reamostragem_pontos: 100\n  janela: trial_inteiro\n",
            "Fréchet",
        ),
        (
            "longitudinal:\n  metodo: dtw\n  reamostragem_pontos: 1\n  janela: trial_inteiro\n",
            ">= 2",
        ),
        (
            "longitudinal:\n  metodo: dtw\n  reamostragem_pontos: 100\n  janela: ate_o_fim\n",
            "desconhecida",
        ),
        (
            (
                "longitudinal:\n  metodo: dtw\n  reamostragem_pontos: 100\n  janela: trial_inteiro\n"
                "  banda_sakoe_chiba: -3\n"
            ),
            "banda",
        ),
    ],
)
def test_invalid_config_is_refused(tmp_path, body, match):
    with pytest.raises(SimilarityConfigError, match=match):
        load_similarity_params(_config(tmp_path, body))


# --- Desempenho (SCRUM-280) ---------------------------------------------------------------


@requires_dtw
def test_performance_50_trajectories_of_180_s():
    """50 trajetórias de 180 s a 25 fps (4.500 amostras), N = 100: matriz 50 × 50.

    Medido em 27/11/2026 (Windows, dtaidistance 2.5.1 com a extensão em C): ~0,3 s.
    O limite aqui é folgado (30 s) para não depender da máquina. Sem a extensão em C o
    mesmo cálculo levou ~80 s em Python puro e o teste é pulado.
    """
    _, use_c = sim._dtw_module()
    if not use_c:
        pytest.skip("dtaidistance sem a extensão em C nesta máquina.")
    rng = np.random.default_rng(0)
    trajectories = [np.cumsum(rng.normal(size=(4500, 2)), axis=0) for _ in range(50)]
    start = time.perf_counter()
    result = similarity_matrix(trajectories, PARAMS)
    elapsed = time.perf_counter() - start
    assert result.distancias.shape == (50, 50)
    assert result.backend == "c"
    assert elapsed < 30.0
