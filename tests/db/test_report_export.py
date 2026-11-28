"""Serviço único de exportação (`barnes.report.export`) no Postgres de teste.

Trials sem trajetória viram pendência com a linha vazia (nunca somem), o
`probes_complementar.csv` sai ao lado do `probes.csv`, e o grupo vazio é avisado.
"""

import csv
import os
from uuid import uuid4

import pytest

from barnes.db.connection import get_connection
from barnes.report.export import EMPTY_GROUP_WARNING, export_probes_csv, export_trials_csv

pytestmark = pytest.mark.skipif(
    not os.environ.get("BARNES_DATABASE_URL"), reason="Postgres de teste"
)


def _trial(conn, exp, maze, phase, day):
    return conn.execute(
        """INSERT INTO trials(experiment_id,maze_config_id,filename,filepath,phase,day_number,
        trial_number_in_day,content_hash,width_px,height_px,fps_declared,fps_real,frame_count,
        duration_s,rotation_deg)
        VALUES(%s,%s,'v.mp4','data/raw/v.mp4',%s,%s,1,%s,64,64,25,25,250,10,0)
        RETURNING id""",
        (exp, maze, phase, day, str(uuid4())),
    ).fetchone()[0]


@pytest.fixture
def dataset():
    conn = get_connection()
    try:
        user = conn.execute(
            "INSERT INTO users(email,name) VALUES(%s,'export') RETURNING id",
            (f"{uuid4()}@test.local",),
        ).fetchone()[0]
        exp = conn.execute(
            "INSERT INTO experiments(user_id,name) VALUES(%s,'export') RETURNING id", (user,)
        ).fetchone()[0]
        conn.execute("INSERT INTO subjects(experiment_id,name) VALUES(%s,'Rato E')", (exp,))
        maze = conn.execute(
            """INSERT INTO maze_configs(experiment_id,name,arena_diameter_cm,hole_count,
            hole_diameter_cm) VALUES(%s,'m',90,12,5) RETURNING id""",
            (exp,),
        ).fetchone()[0]
        acquisition = _trial(conn, exp, maze, "acquisition", 1)
        probe = _trial(conn, exp, maze, "probe", 5)
        yield conn, exp, acquisition, probe
    finally:
        conn.rollback()
        conn.close()


def _rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_trials_export_keeps_pending_trials_and_warns_empty_group(dataset, tmp_path):
    conn, exp, acquisition, _probe = dataset
    outcome = export_trials_csv(conn, exp, out_dir=tmp_path, tempo_limite_s=180)
    assert outcome.count == 1
    assert [p.trial_id for p in outcome.pendencias] == [acquisition]
    assert EMPTY_GROUP_WARNING in outcome.avisos
    assert [f.name for f in outcome.files] == ["trials.csv", f"trial_{acquisition}.csv"]
    rows = _rows(tmp_path / "trials.csv")
    assert rows[0]["animal"] == "Rato E"
    assert rows[0]["group"] == ""


def test_probes_export_writes_the_complementar_next_to_probes(dataset, tmp_path):
    conn, exp, _acquisition, probe = dataset
    conn.execute("UPDATE experiments SET group_label = 'WT' WHERE id = %s", (exp,))
    outcome = export_probes_csv(conn, exp, out_dir=tmp_path)
    names = [f.name for f in outcome.files]
    assert names[:2] == ["probes.csv", "probes_complementar.csv"]
    assert f"probe_{probe}.csv" in names
    assert EMPTY_GROUP_WARNING not in outcome.avisos
    assert any("sem análise de palpite" in aviso for aviso in outcome.avisos)
    assert [p.trial_id for p in outcome.pendencias] == [probe]
    complementar = _rows(tmp_path / "probes_complementar.csv")
    assert complementar[0]["trial_id"] == str(probe)
    assert complementar[0]["group"] == "WT"
    assert complementar[0]["correct_guess"] == ""
    assert _rows(tmp_path / "probes.csv")[0]["group"] == "WT"
