"""US-26 no Postgres de teste: alvo histórico, `resultado_probe` (0015) e marca de probe."""

import os
from datetime import UTC, datetime
from uuid import uuid4

import numpy as np
import psycopg
import pytest

from barnes.db.catalog import list_catalog
from barnes.db.connection import get_connection
from barnes.db.executions import record_processing_execution
from barnes.db.export import list_trial_ids_by_phase
from barnes.db.maze_configs import insert_maze_config
from barnes.db.probe import get_probe_result, historical_target, insert_probe_result
from barnes.events.probe import ProbeAnalysisError, ProbeParams, analyze_probe
from barnes.geometry.holes import generate_holes
from barnes.geometry.reference_frame import MissingRotationError
from barnes.provenance import GitState, ThresholdsSnapshot

pytestmark = pytest.mark.skipif(
    not os.environ.get("BARNES_DATABASE_URL"), reason="Postgres de teste"
)


def _geometry(start_angle_deg):
    return generate_holes(
        center_x_px=200,
        center_y_px=200,
        platform_radius_px=150,
        hole_count=12,
        start_angle_deg=start_angle_deg,
        target_hole_number=3,
        hole_radius_px=6,
    )


def _trial(conn, exp, maze, phase, day, number, rotation):
    return conn.execute(
        """INSERT INTO trials(experiment_id,maze_config_id,filename,filepath,phase,day_number,
        trial_number_in_day,content_hash,width_px,height_px,fps_declared,fps_real,frame_count,
        duration_s,rotation_deg)
        VALUES(%s,%s,'v.mp4','data/raw/v.mp4',%s,%s,%s,%s,400,400,25,25,250,10,%s)
        RETURNING id""",
        (exp, maze, phase, day, number, str(uuid4()), rotation),
    ).fetchone()[0]


def _execution(conn, trial, maze):
    return record_processing_execution(
        conn,
        trial_id=trial,
        maze_config_id=maze,
        parameters={"comando": "probe analyze"},
        thresholds=ThresholdsSnapshot(values={"test": True}, sha256="b" * 64, path="test"),
        git=GitState(commit="a" * 40, dirty=False),
        video_hash="c" * 64,
        started_at=datetime.now(UTC),
    )


@pytest.fixture
def dataset():
    conn = get_connection()
    try:
        user = conn.execute(
            "INSERT INTO users(email,name) VALUES(%s,'US26') RETURNING id",
            (f"{uuid4()}@test.local",),
        ).fetchone()[0]
        exp = conn.execute(
            "INSERT INTO experiments(user_id,name) VALUES(%s,'US26') RETURNING id", (user,)
        ).fetchone()[0]
        conn.execute("INSERT INTO subjects(experiment_id,name) VALUES(%s,'Rato P')", (exp,))
        kw = {"experiment_id": exp, "arena_diameter_cm": 92, "hole_diameter_cm": 5}
        training_maze = insert_maze_config(conn, name="treino", geometry=_geometry(0.0), **kw)
        # Montagem do probe marcada com a plataforma rotacionada 60° e o buraco 3 como
        # "alvo": a análise NÃO pode usar esse alvo.
        probe_maze = insert_maze_config(conn, name="probe", geometry=_geometry(60.0), **kw)
        trials = {
            "d1": _trial(conn, exp, training_maze, "acquisition", 1, 1, 30.0),
            "d4t1": _trial(conn, exp, training_maze, "acquisition", 4, 1, 0.0),
            # Último treino antes do probe: rotação 90°, alvo da sala em 90° = buraco 0.
            "d4t2": _trial(conn, exp, training_maze, "acquisition", 4, 2, 90.0),
            "probe": _trial(conn, exp, probe_maze, "probe", 5, 1, 60.0),
            "d6": _trial(conn, exp, training_maze, "acquisition", 6, 1, 0.0),  # depois do probe
        }
        yield conn, exp, training_maze, probe_maze, trials
    finally:
        conn.rollback()
        conn.close()


def test_historical_target_is_the_last_training_before_the_probe(dataset):
    conn, _exp, training_maze, _probe_maze, trials = dataset
    target = historical_target(conn, trials["probe"])
    assert target.treino_trial_id == trials["d4t2"]  # nem o d1, nem o d6 (posterior)
    assert target.treino_maze_config_id == training_maze
    assert target.treino_rotation_deg == 90.0
    # Rotação 90° = 3 buracos: o buraco 0 ocupa a posição de sala do alvo (90°).
    assert target.treino_buraco_platform == 0
    assert target.angulo_deg_room == pytest.approx(90.0)


def test_without_previous_training_the_analysis_is_refused(dataset):
    conn, _exp, _training_maze, _probe_maze, trials = dataset
    conn.execute(
        "UPDATE trials SET phase = 'habituation' WHERE id = ANY(%s)",
        ([trials["d1"], trials["d4t1"], trials["d4t2"]],),
    )
    with pytest.raises(ProbeAnalysisError, match="não tem trial de treino"):
        historical_target(conn, trials["probe"])


def test_non_probe_trial_is_refused(dataset):
    conn, *_rest, trials = dataset
    with pytest.raises(ProbeAnalysisError, match="não 'probe'"):
        historical_target(conn, trials["d4t2"])


def test_training_without_rotation_is_refused(dataset):
    conn, *_rest, trials = dataset
    conn.execute("UPDATE trials SET rotation_deg = NULL WHERE id = %s", (trials["d4t2"],))
    with pytest.raises(MissingRotationError, match=f"#{trials['d4t2']}"):
        historical_target(conn, trials["probe"])


def _result(dataset_target, *, guess_hole=1):
    from barnes.events.entry import EntryEvent
    from barnes.events.sequence import build_sequence

    geometry = _geometry(60.0)
    entry = EntryEvent(
        hole_number=guess_hole,
        quadro=25,
        t_s=1.0,
        confirmed_at_s=1.2,
        delta_latency=0.0,
        delta_distance_cm=0.0,
        total_latency=None,
        total_distance_cm=None,
        discovery_quadro=25,
        discovery_t_s=1.0,
        dwell_s=0.4,
        dwell_interpolado=False,
    )
    sequence = build_sequence([entry], geometry=geometry, rotation_deg=60.0, target_hole_number=1)
    angles = np.radians(np.full(50, 100.0))
    return analyze_probe(
        sequence=sequence,
        t_s=np.arange(50) / 25.0,
        x_cm_room=60 * np.cos(angles),
        y_cm_room=60 * np.sin(angles),
        target=dataset_target,
        target_hole_platform=1,
        params=ProbeParams("quadrante", 90),
    )


def test_insert_and_read_the_probe_result(dataset):
    conn, _exp, _training_maze, probe_maze, trials = dataset
    target = historical_target(conn, trials["probe"])
    result = _result(target)
    execution = _execution(conn, trials["probe"], probe_maze)
    insert_probe_result(
        conn,
        trials["probe"],
        execucao_id=execution,
        result=result,
        calculated_at=datetime.now(UTC),
    )
    stored = get_probe_result(conn, trials["probe"])
    assert stored.execucao_id == execution
    assert stored.treino_trial_id == trials["d4t2"]
    assert stored.alvo_angulo_deg_room == pytest.approx(90.0)
    assert stored.alvo_buraco_platform == 1
    assert stored.primary_guess_buraco_platform == 1
    assert stored.correct_guess is True
    assert stored.regiao_tipo == "quadrante"
    assert stored.tempo_regiao_s == pytest.approx(2.0)
    assert stored.fracao_tempo_regiao == pytest.approx(1.0)
    assert (stored.checagens_regiao, stored.checagens_total) == (1, 1)
    assert get_probe_result(conn, trials["d4t2"]) is None


def test_schema_refuses_a_probe_result_for_a_training_trial(dataset):
    conn, _exp, training_maze, _probe_maze, trials = dataset
    target = historical_target(conn, trials["probe"])
    execution = _execution(conn, trials["d4t1"], training_maze)
    with pytest.raises(psycopg.errors.RaiseException, match="não é probe"):
        insert_probe_result(
            conn,
            trials["d4t1"],
            execucao_id=execution,
            result=_result(target),
            calculated_at=datetime.now(UTC),
        )


def test_schema_refuses_an_incoherent_guess(dataset):
    conn, _exp, _training_maze, probe_maze, trials = dataset
    execution = _execution(conn, trials["probe"], probe_maze)
    with pytest.raises(psycopg.errors.CheckViolation, match="palpite_coerente"):
        conn.execute(
            """INSERT INTO resultado_probe(trial_id, execucao_id, treino_trial_id,
            alvo_angulo_deg_room, alvo_buraco_platform, primary_guess_buraco_platform,
            correct_guess, regiao_tipo, regiao_largura_graus, tempo_regiao_s,
            tempo_observado_s, checagens_regiao, checagens_total)
            VALUES (%s, %s, %s, 90, 1, 2, NULL, 'quadrante', 90, 1, 2, 0, 1)""",
            (trials["probe"], execution, trials["d4t2"]),
        )


def test_catalog_and_export_tell_the_probe_apart(dataset):
    # SCRUM-292: a marca de probe é `trials.phase`, visível no catálogo e na exportação.
    conn, exp, *_rest, trials = dataset
    phases = {entry.trial_id: entry.fase for entry in list_catalog(conn, experiment_id=exp)}
    assert phases[trials["probe"]] == "probe"
    assert {phases[t] for k, t in trials.items() if k != "probe"} == {"acquisition"}
    assert list_trial_ids_by_phase(conn, exp, "probe") == [trials["probe"]]
    assert trials["probe"] not in list_trial_ids_by_phase(conn, exp, "acquisition")
