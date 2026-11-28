"""Leitura do conjunto da similaridade de trajetórias (US-24) no Postgres de teste."""

import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from barnes.db.connection import get_connection
from barnes.db.executions import record_processing_execution
from barnes.db.longitudinal import (
    latest_entry_execution_id,
    list_similarity_trials,
    target_entry_time,
)
from barnes.provenance import GitState, ThresholdsSnapshot

pytestmark = pytest.mark.skipif(
    not os.environ.get("BARNES_DATABASE_URL"), reason="Postgres de teste"
)


def _execution(conn, trial, maze, command):
    return record_processing_execution(
        conn,
        trial_id=trial,
        maze_config_id=maze,
        parameters={"comando": command},
        thresholds=ThresholdsSnapshot(values={"test": True}, sha256="b" * 64, path="test"),
        git=GitState(commit="a" * 40, dirty=False),
        video_hash="c" * 64,
        started_at=datetime.now(UTC),
    )


def _entry(conn, trial, execution, hole_id, quadro, t_s):
    conn.execute(
        """INSERT INTO evento_buraco(trial_id, hole_id, execucao_id, tipo, quadro, t_s)
        VALUES (%s, %s, %s, 'entrada', %s, %s)""",
        (trial, hole_id, execution, quadro, t_s),
    )


@pytest.fixture
def dataset():
    conn = get_connection()
    try:
        user = conn.execute(
            "INSERT INTO users(email,name) VALUES(%s,'US24') RETURNING id",
            (f"{uuid4()}@test.local",),
        ).fetchone()[0]
        exp = conn.execute(
            "INSERT INTO experiments(user_id,name) VALUES(%s,'US24') RETURNING id", (user,)
        ).fetchone()[0]
        conn.execute("INSERT INTO subjects(experiment_id,name) VALUES(%s,'Rato A')", (exp,))
        maze = conn.execute(
            """INSERT INTO maze_configs(experiment_id,name,arena_diameter_cm,hole_count,
            hole_diameter_cm,px_per_10cm,calibration_date)
            VALUES(%s,'maze',90,4,5,100,CURRENT_DATE) RETURNING id""",
            (exp,),
        ).fetchone()[0]
        holes = {
            number: conn.execute(
                """INSERT INTO holes(maze_config_id,hole_number,angle_deg,x_px,y_px,radius_px,
                is_target) VALUES(%s,%s,%s,0,0,5,%s) RETURNING id""",
                (maze, number, 90.0 * number, number == 2),
            ).fetchone()[0]
            for number in range(4)
        }
        trials = {}
        for key, phase, day, rotation in (
            ("d2", "acquisition", 2, 0.0),
            ("d1", "acquisition", 1, None),
            ("probe", "probe", 5, 0.0),
        ):
            trials[key] = conn.execute(
                """INSERT INTO trials(experiment_id,maze_config_id,filename,filepath,phase,
                day_number,trial_number_in_day,content_hash,width_px,height_px,fps_declared,
                fps_real,frame_count,duration_s,rotation_deg)
                VALUES(%s,%s,'v.mp4','data/raw/v.mp4',%s,%s,1,%s,64,64,25,25,250,10,%s)
                RETURNING id""",
                (exp, maze, phase, day, str(uuid4()), rotation),
            ).fetchone()[0]
        yield conn, exp, maze, holes, trials
    finally:
        conn.rollback()
        conn.close()


def test_lists_the_set_with_rotation_and_quality_in_session_order(dataset):
    conn, exp, maze, _holes, trials = dataset
    rows = list_similarity_trials(conn, experiment_id=exp)
    assert [r.trial_id for r in rows] == [trials["d1"], trials["d2"], trials["probe"]]
    first = rows[0]
    assert (first.animal, first.sessao, first.trial_no_dia, first.fase) == (
        "Rato A",
        1,
        1,
        "acquisition",
    )
    assert first.maze_config_id == maze
    assert first.rotation_deg is None  # não registrada: quem decide é require_rotations
    assert rows[1].rotation_deg == 0.0
    assert first.qualidade_pose is None or isinstance(first.qualidade_pose, str)


def test_filters_by_phase_and_ids(dataset):
    conn, exp, _maze, _holes, trials = dataset
    rows = list_similarity_trials(conn, experiment_id=exp, phase="acquisition")
    assert {r.trial_id for r in rows} == {trials["d1"], trials["d2"]}
    rows = list_similarity_trials(conn, trial_ids=[trials["probe"], trials["d2"]])
    assert [r.trial_id for r in rows] == [trials["d2"], trials["probe"]]


def test_missing_or_filtered_out_ids_are_refused(dataset):
    conn, exp, _maze, _holes, trials = dataset
    with pytest.raises(ValueError, match=f"#{trials['probe']}"):
        list_similarity_trials(
            conn, experiment_id=exp, phase="acquisition", trial_ids=[trials["probe"]]
        )
    with pytest.raises(ValueError, match="Informe"):
        list_similarity_trials(conn)
    with pytest.raises(ValueError, match="Fase"):
        list_similarity_trials(conn, experiment_id=exp, phase="treino")


def test_target_entry_comes_from_the_latest_events_enter_execution(dataset):
    conn, _exp, maze, holes, trials = dataset
    trial = trials["d2"]
    assert latest_entry_execution_id(conn, trial) is None  # nunca avaliado
    _execution(conn, trial, maze, "metrics displacement")  # outro comando não conta
    old = _execution(conn, trial, maze, "events enter")
    _entry(conn, trial, old, holes[2], 50, 2.0)
    new = _execution(conn, trial, maze, "events enter")
    _entry(conn, trial, new, holes[1], 40, 1.6)
    _entry(conn, trial, new, holes[2], 90, 3.6)
    _entry(conn, trial, new, holes[2], 120, 4.8)
    assert latest_entry_execution_id(conn, trial) == new
    assert target_entry_time(
        conn, trial_id=trial, execucao_id=new, target_hole_number=2
    ) == pytest.approx(3.6)
    # Avaliado e sem entrada no alvo: None (não entrou), diferente de "não avaliado".
    assert target_entry_time(conn, trial_id=trial, execucao_id=new, target_hole_number=3) is None
