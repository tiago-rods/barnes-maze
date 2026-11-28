"""Análise do probe trial (US-26): palpite, acerto e região-alvo, cálculo puro.

Montagens sintéticas com rotação DIFERENTE entre o treino e o probe: o acerto só sai
certo no referencial da sala, nunca pelo índice do buraco nem pelo alvo marcado na
montagem do probe.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from barnes.events.entry import EntryEvent
from barnes.events.probe import (
    HistoricalTarget,
    ProbeConfigError,
    ProbeParams,
    analyze_probe,
    angle_in_region,
    load_probe_params,
    primary_guess,
    time_in_region,
)
from barnes.events.sequence import build_sequence
from barnes.geometry.holes import generate_holes
from barnes.geometry.reference_frame import (
    hole_to_room_angle,
    room_angle_to_hole,
    target_hole_for_trial,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PARAMS = ProbeParams(regiao_alvo_tipo="quadrante", regiao_alvo_largura_graus=90)

# Treino: 12 buracos a cada 30°, buraco 0 em 0° na imagem, alvo = buraco 3, rotação 0.
TRAINING = generate_holes(
    center_x_px=200,
    center_y_px=200,
    platform_radius_px=150,
    hole_count=12,
    start_angle_deg=0.0,
    target_hole_number=3,
    hole_radius_px=6,
)
TRAINING_ROTATION = 0.0
# Probe: plataforma rotacionada 60° (montagem marcada nessa pose: buraco 0 em 60° na
# imagem). O operador deixou o buraco 3 marcado como alvo na montagem do probe.
PROBE = generate_holes(
    center_x_px=200,
    center_y_px=200,
    platform_radius_px=150,
    hole_count=12,
    start_angle_deg=60.0,
    target_hole_number=3,
    hole_radius_px=6,
)
PROBE_ROTATION = 60.0


def _historical() -> HistoricalTarget:
    hole = target_hole_for_trial(TRAINING, rotation_deg=TRAINING_ROTATION)
    return HistoricalTarget(
        treino_trial_id=10,
        treino_maze_config_id=1,
        treino_rotation_deg=TRAINING_ROTATION,
        treino_buraco_platform=hole,
        angulo_deg_room=hole_to_room_angle(TRAINING, hole, rotation_deg=TRAINING_ROTATION),
    )


def _entry(hole: int, t_s: float) -> EntryEvent:
    quadro = round(t_s * 25)
    return EntryEvent(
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


def _sequence(*checks: tuple[int, float]):
    target = room_angle_to_hole(PROBE, _historical().angulo_deg_room, rotation_deg=PROBE_ROTATION)
    entries = [_entry(hole, t) for hole, t in checks]
    return tuple(
        build_sequence(
            entries, geometry=PROBE, rotation_deg=PROBE_ROTATION, target_hole_number=target
        )
    ), target


def test_historical_target_is_in_the_room_frame():
    target = _historical()
    assert target.treino_buraco_platform == 3
    assert target.angulo_deg_room == pytest.approx(90.0)
    # No probe rotacionado 60°, a posição 90° da sala é ocupada pelo buraco 1, não pelo 3.
    assert room_angle_to_hole(PROBE, 90.0, rotation_deg=PROBE_ROTATION) == 1


# --- Cenário 1: palpite correto (SCRUM-293, SCRUM-295) -----------------------------------


def test_scenario_1_first_check_at_the_trained_room_position_is_correct():
    sequence, target_hole = _sequence((1, 2.0), (5, 6.0), (1, 9.0))
    guess = primary_guess(
        sequence, target_hole_platform=target_hole, target_deg_room=_historical().angulo_deg_room
    )
    assert target_hole == 1
    assert guess.primary_guess_buraco_platform == 1
    assert guess.primary_guess_angulo_deg_room == pytest.approx(90.0)
    assert guess.primary_guess_t_s == pytest.approx(2.0)
    assert guess.correct_guess is True
    assert guess.distancia_angular_deg == pytest.approx(0.0)


# --- Cenário 2: palpite incorreto --------------------------------------------------------


def test_scenario_2_first_check_elsewhere_is_wrong_even_on_the_probe_marked_target():
    # O buraco 3 é o "alvo" marcado na montagem do probe e era o índice do alvo no treino,
    # mas no probe rotacionado ele está em 150° na sala: palpite errado.
    sequence, target_hole = _sequence((3, 1.5), (1, 4.0))
    guess = primary_guess(
        sequence, target_hole_platform=target_hole, target_deg_room=_historical().angulo_deg_room
    )
    assert guess.primary_guess_buraco_platform == 3
    assert guess.primary_guess_angulo_deg_room == pytest.approx(150.0)
    assert guess.correct_guess is False
    assert guess.distancia_angular_deg == pytest.approx(60.0)


def test_no_check_means_no_guess_not_a_wrong_guess():
    guess = primary_guess((), target_hole_platform=1, target_deg_room=90.0)
    assert guess.primary_guess_buraco_platform is None
    assert guess.correct_guess is None


# --- Cenário 4: tempo na região-alvo (SCRUM-296) -----------------------------------------


def _circle_route(angles_deg: np.ndarray, radius: float = 60.0):
    rad = np.radians(angles_deg)
    return radius * np.cos(rad), radius * np.sin(rad)


def test_scenario_4_time_in_the_target_quadrant():
    # 100 amostras a 25 fps: 40 no quadrante do alvo (90°), 60 no quadrante oposto (270°).
    t_s = np.arange(100) / 25.0
    angles = np.concatenate([np.full(40, 100.0), np.full(60, 270.0)])
    x, y = _circle_route(angles)
    region = time_in_region(t_s, x, y, target_deg_room=90.0, width_deg=90.0)
    assert region.tempo_regiao_s == pytest.approx(40 / 25.0)
    assert region.tempo_fora_s == pytest.approx(60 / 25.0)
    assert region.tempo_sem_pose_s == 0
    assert region.tempo_total_s == pytest.approx(4.0)
    assert region.fracao_regiao == pytest.approx(0.4)
    assert region.fracao_acaso == pytest.approx(0.25)
    assert region.quadrantes_s == pytest.approx(
        {"alvo": 1.6, "horario": 0.0, "oposto": 2.4, "anti_horario": 0.0}
    )


def test_missing_pose_is_not_counted_in_any_region():
    t_s = np.arange(10) / 10.0
    x, y = _circle_route(np.full(10, 90.0))
    x[3:7] = np.nan
    region = time_in_region(t_s, x, y, target_deg_room=90.0, width_deg=90.0)
    assert region.tempo_regiao_s == pytest.approx(0.6)
    assert region.tempo_sem_pose_s == pytest.approx(0.4)
    assert region.fracao_regiao == pytest.approx(1.0)


def test_region_border_is_inclusive_and_symmetric():
    angles = np.array([45.0, 135.0, 45.1, 135.1, 0.0, 180.0])
    np.testing.assert_array_equal(
        angle_in_region(angles, 90.0, 90.0), [True, True, True, False, False, False]
    )
    # Atravessa o 0°: alvo em 10°, setor de 90° vai de 325° a 55°.
    np.testing.assert_array_equal(
        angle_in_region(np.array([330.0, 50.0, 60.0, 320.0]), 10.0, 90.0),
        [True, True, False, False],
    )


def test_center_of_the_platform_counts_as_outside():
    region = time_in_region(
        np.array([0.0, 1.0]),
        np.array([0.0, 0.0]),
        np.array([0.0, 60.0]),
        target_deg_room=90.0,
        width_deg=90.0,
    )
    assert region.tempo_regiao_s == pytest.approx(1.0)  # só a amostra em (0, 60), a 90°
    assert region.tempo_fora_s == pytest.approx(1.0)


def test_other_widths_skip_the_quadrant_breakdown():
    t_s = np.arange(5, dtype=float)
    x, y = _circle_route(np.full(5, 90.0))
    region = time_in_region(t_s, x, y, target_deg_room=90.0, width_deg=60.0)
    assert region.quadrantes_s is None
    assert region.fracao_acaso == pytest.approx(60 / 360)


# --- Análise completa ---------------------------------------------------------------------


def test_analyze_probe_counts_checks_in_the_region():
    # Buraco 1 = 90° (alvo), buraco 2 = 120° (na região), buraco 5 = 210° (fora).
    sequence, target_hole = _sequence((2, 1.0), (1, 3.0), (5, 6.0), (1, 8.0))
    t_s = np.arange(250) / 25.0
    x, y = _circle_route(np.linspace(80.0, 200.0, 250))
    result = analyze_probe(
        sequence=sequence,
        t_s=t_s,
        x_cm_room=x,
        y_cm_room=y,
        target=_historical(),
        target_hole_platform=target_hole,
        params=PARAMS,
    )
    assert result.palpite.primary_guess_buraco_platform == 2
    assert result.palpite.correct_guess is False
    assert result.checagens_total == 4
    assert result.checagens_regiao == 3
    assert result.checagens_alvo == 2
    # De 80° a 135° (dentro) de um arco de 80° a 200°: 55/120 do tempo.
    assert result.regiao.fracao_regiao == pytest.approx(55 / 120, abs=0.01)
    record = result.as_record()
    assert record["parametros"] == {
        "regiao_alvo_tipo": "quadrante",
        "regiao_alvo_largura_graus": 90.0,
    }
    assert record["alvo_historico"]["treino_trial_id"] == 10


def test_analyze_probe_without_checks_warns():
    t_s = np.arange(10) / 10.0
    x, y = _circle_route(np.full(10, 90.0))
    result = analyze_probe(
        sequence=(),
        t_s=t_s,
        x_cm_room=x,
        y_cm_room=y,
        target=_historical(),
        target_hole_platform=1,
        params=PARAMS,
    )
    assert result.palpite.correct_guess is None
    assert result.checagens_total == 0
    assert any("Nenhum buraco checado" in aviso for aviso in result.avisos)


# --- Configuração -------------------------------------------------------------------------


def test_production_config_uses_the_team_quadrant():
    assert load_probe_params(REPO_ROOT / "configs" / "default.yaml") == PARAMS


@pytest.mark.parametrize(
    ("body", "match"),
    [
        ("outra: 1\n", "ausente"),
        ("probe:\n  regiao_alvo_tipo: null\n  regiao_alvo_largura_graus: 90\n", "vazio"),
        ("probe:\n  regiao_alvo_tipo: circulo\n  regiao_alvo_largura_graus: 90\n", "desconhecido"),
        ("probe:\n  regiao_alvo_tipo: quadrante\n  regiao_alvo_largura_graus: 0\n", r"\(0, 360\]"),
        (
            "probe:\n  regiao_alvo_tipo: quadrante\n  regiao_alvo_largura_graus: 400\n",
            r"\(0, 360\]",
        ),
    ],
)
def test_invalid_probe_config_is_refused(tmp_path, body, match):
    path = tmp_path / "default.yaml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(ProbeConfigError, match=match):
        load_probe_params(path)


def test_trained_angle_matches_geometry_for_any_rotation():
    # A posição do alvo na sala não depende do índice: com o treino rotacionado 90°, o
    # buraco que ocupa o alvo muda, mas o ângulo na sala continua 90°.
    hole = target_hole_for_trial(TRAINING, rotation_deg=90.0)
    assert hole != 3
    assert math.isclose(hole_to_room_angle(TRAINING, hole, rotation_deg=90.0), 90.0)
