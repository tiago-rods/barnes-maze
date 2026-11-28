"""Fase 2 do assistente web: download restrito, saúde, rotação obrigatória, exportação e
concordância pelo serviço único, e o job de similaridade sob demanda.

Sem banco: as dependências de banco e fila são substituídas por monkeypatch.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))  # `web/` fica fora de `src/`

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("rq")

from fastapi import FastAPI
from fastapi.testclient import TestClient

from barnes.longitudinal.run import SimilarityRun
from barnes.longitudinal.similarity import MissingLongitudinalExtraError
from barnes.report.downloads import DownloadForbidden, media_type, resolve_download
from barnes.report.export import ExportOutcome, Pendencia
from web.backend.app.deps import get_db
from web.backend.app.jobs import similarity_jobs
from web.backend.app.routers import health, longitudinal, report, trials
from web.backend.app.schemas.health import ComponentHealth


def _client(*routers) -> TestClient:
    app = FastAPI()
    for router in routers:
        app.include_router(router.router)
    app.dependency_overrides[get_db] = lambda: iter([object()])
    return TestClient(app)


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Pasta do servidor com dados de relatório e um .env que não pode sair."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data" / "processed").mkdir(parents=True)
    (tmp_path / "data" / "processed" / "trials.csv").write_text("animal,group\n", encoding="utf-8")
    heatmap = tmp_path / "data" / "reports" / "similarity" / "s-1" / "heatmap.png"
    heatmap.parent.mkdir(parents=True)
    heatmap.write_bytes(b"\x89PNG\r\n\x1a\n")
    (tmp_path / "data" / "raw").mkdir()
    (tmp_path / "data" / "raw" / "video.mp4").write_bytes(b"video")
    (tmp_path / ".env").write_text(
        "BARNES_DATABASE_URL=postgresql://u:SENHA@h/db\n", encoding="utf-8"
    )
    return tmp_path


# --- 1. Download restrito ------------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [".env", "data/processed/../../.env", "data/raw/video.mp4", "data/processed/../raw/video.mp4"],
)
def test_download_outside_report_dirs_is_403(workspace, path):
    response = _client(report).get("/api/report/download", params={"path": path})
    assert response.status_code == 403
    assert "SENHA" not in response.text


def test_download_absolute_path_outside_is_403(workspace):
    absolute = str(workspace / ".env")
    assert _client(report).get("/api/report/download", params={"path": absolute}).status_code == 403


def test_download_inside_report_dirs_is_200_with_media_type(workspace):
    client = _client(report)
    csv = client.get("/api/report/download", params={"path": "data/processed/trials.csv"})
    assert csv.status_code == 200
    assert csv.headers["content-type"].startswith("text/csv")
    assert "attachment" in csv.headers["content-disposition"]
    png = client.get(
        "/api/report/download", params={"path": "data/reports/similarity/s-1/heatmap.png"}
    )
    assert png.status_code == 200
    assert png.headers["content-type"] == "image/png"
    assert "attachment" not in png.headers.get("content-disposition", "")


def test_download_missing_file_inside_is_404(workspace):
    response = _client(report).get("/api/report/download", params={"path": "data/processed/x.csv"})
    assert response.status_code == 404


def test_resolve_download_service(workspace):
    assert resolve_download("data/processed/trials.csv").name == "trials.csv"
    with pytest.raises(DownloadForbidden):
        resolve_download(".env")
    assert media_type(Path("a.md")).startswith("text/markdown")
    assert media_type(Path("a.bin")) == "application/octet-stream"


# --- 5. Saúde ------------------------------------------------------------------------------


def test_health_reports_each_component(monkeypatch):
    monkeypatch.setattr(
        health,
        "database_status",
        lambda: SimpleNamespace(ok=True, detail="ok", pending_migrations=()),
    )
    monkeypatch.setattr(
        health, "queue_status", lambda: (ComponentHealth(ok=True, detail="fila ok"), 0)
    )
    body = _client(health).get("/api/health").json()
    assert body["database"]["ok"] is True
    assert body["queue"]["ok"] is True
    assert body["workers"] == 0
    assert body["workers_health"]["ok"] is False
    assert "worker" in body["workers_health"]["detail"]
    assert body["ok"] is False


def test_health_flags_pending_migrations(monkeypatch):
    monkeypatch.setattr(
        health,
        "database_status",
        lambda: SimpleNamespace(
            ok=False, detail="1 migração pendente", pending_migrations=("0016_x.sql",)
        ),
    )
    monkeypatch.setattr(health, "queue_status", lambda: (ComponentHealth(ok=True, detail="ok"), 1))
    body = _client(health).get("/api/health").json()
    assert body["pending_migrations"] == ["0016_x.sql"]
    assert body["ok"] is False


def test_queue_down_never_exposes_the_password():
    status, workers = health.queue_status("redis://:segredo@127.0.0.1:6399/0")
    assert status.ok is False
    assert workers is None
    assert "127.0.0.1:6399" in status.detail
    assert "segredo" not in status.detail


# --- 4. Rotação obrigatória ----------------------------------------------------------------

TRIAL = {
    "path": "v.mp4",
    "experiment_id": 1,
    "maze_config_id": 1,
    "phase": "acquisition",
    "day_number": 1,
    "trial_number_in_day": 1,
}


def test_load_trial_without_rotation_is_422():
    response = _client(trials).post("/api/trials", json=TRIAL)
    assert response.status_code == 422
    assert any(issue["loc"][-1] == "rotation_deg" for issue in response.json()["detail"])


def test_load_trial_with_explicit_zero_rotation_is_accepted(monkeypatch):
    calls = {}

    def enqueue(func, kwargs, *, kind, trial_id):
        calls.update(kwargs=kwargs, kind=kind)
        return 7

    monkeypatch.setattr(trials, "enqueue_tracked", enqueue)
    response = _client(trials).post("/api/trials", json={**TRIAL, "rotation_deg": 0})
    assert response.status_code == 202
    assert calls["kwargs"]["rotation_deg"] == 0
    assert calls["kind"] == "video_load"


# --- 3. Exportação pelo serviço único ------------------------------------------------------


def test_export_router_returns_every_file_pending_and_warning(monkeypatch, tmp_path):
    outcome = ExportOutcome(
        path=tmp_path / "probes.csv",
        files=(tmp_path / "probes.csv", tmp_path / "probes_complementar.csv"),
        count=1,
        pendencias=(Pendencia(5, "trajetória ainda não gerada"),),
        avisos=("grupo vazio",),
    )
    monkeypatch.setattr(report, "export_probes_csv", lambda conn, exp, *, out_dir: outcome)
    body = _client(report).post("/api/report/probes", json={"experiment_id": 3}).json()
    assert [Path(f).name for f in body["files"]] == ["probes.csv", "probes_complementar.csv"]
    assert body["pendencias"] == [{"trial_id": 5, "motivo": "trajetória ainda não gerada"}]
    assert body["avisos"] == ["grupo vazio"]


def test_set_group_refuses_empty_group():
    response = _client(report).post(
        "/api/report/set-group", json={"experiment_id": 1, "group": " "}
    )
    assert response.status_code == 400


# --- 7. Concordância pela web --------------------------------------------------------------


def test_concordance_router_writes_under_data_reports_never_docs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "configs").mkdir()
    shutil.copy(ROOT / "configs" / "default.yaml", tmp_path / "configs" / "default.yaml")
    response = _client(report).post("/api/report/concordancia")
    assert response.status_code == 200
    body = response.json()
    # Sem nenhuma rodada em data/: nunca "aprovado".
    assert body["status_geral"] == "bloqueado"
    assert {s["status"] for s in body["secoes"]} == {"bloqueado"}
    assert body["markdown"] == "data/reports/concordancia/relatorio-concordancia.md"
    assert (tmp_path / "data" / "reports" / "concordancia" / "relatorio-concordancia.md").is_file()
    assert not (tmp_path / "docs").exists()


# --- 6. Similaridade sob demanda -----------------------------------------------------------


@pytest.fixture
def job_harness(monkeypatch):
    calls = {"failed": None, "finished": False}
    monkeypatch.setattr(similarity_jobs, "get_current_job", lambda: SimpleNamespace(id="rq-9"))
    monkeypatch.setattr(similarity_jobs, "get_connection", lambda dsn=None: _NullConnection())
    monkeypatch.setattr(similarity_jobs, "mark_started", lambda conn, job_id: None)
    monkeypatch.setattr(
        similarity_jobs, "mark_finished", lambda conn, job_id, execucao: calls.update(finished=True)
    )
    monkeypatch.setattr(
        similarity_jobs, "mark_failed", lambda conn, job_id, message: calls.update(failed=message)
    )
    return calls


class _NullConnection:
    def __enter__(self):
        return object()

    def __exit__(self, *exc):
        return False


def test_similarity_job_returns_the_files_for_the_dashboard(job_harness, monkeypatch, tmp_path):
    directory = tmp_path / "data" / "reports" / "similarity" / "similarity-abc"
    run = SimilarityRun(
        directory=directory,
        manifest={"trial_ids": [1, 2]},
        avisos=("Trial #2 censurado",),
        excluidos=({"trial_id": 3, "motivo": "qualidade de pose insuficiente"},),
        resumo="Matriz 2×2",
    )
    seen = {}

    def compute(**kwargs):
        seen.update(kwargs)
        return run

    monkeypatch.setattr(similarity_jobs, "compute_similarity", compute)
    result = similarity_jobs.run_similarity(experiment_id=4, fase="acquisition")
    assert seen["experiment_id"] == 4 and seen["fase"] == "acquisition"
    assert result["heatmap"].endswith("similarity-abc/heatmap.png")
    assert result["matriz"].endswith("similarity-abc/matriz.csv")
    assert result["excluidos"] == [{"trial_id": 3, "motivo": "qualidade de pose insuficiente"}]
    assert job_harness["finished"] is True


def test_similarity_job_without_the_extra_fails_with_a_readable_message(job_harness, monkeypatch):
    def compute(**kwargs):
        raise MissingLongitudinalExtraError()

    monkeypatch.setattr(similarity_jobs, "compute_similarity", compute)
    with pytest.raises(MissingLongitudinalExtraError):
        similarity_jobs.run_similarity(experiment_id=4)
    assert "--extra longitudinal" in job_harness["failed"]
    assert job_harness["finished"] is False


def test_similarity_router_enqueues_an_on_demand_job(monkeypatch):
    calls = {}

    def enqueue(func, kwargs, *, kind, trial_id):
        calls.update(func=func, kwargs=kwargs, kind=kind, trial_id=trial_id)
        return 11

    monkeypatch.setattr(longitudinal, "enqueue_tracked", enqueue)
    response = _client(longitudinal).post("/api/longitudinal/similarity", json={"experiment_id": 4})
    assert response.status_code == 202
    assert response.json() == {"job_id": 11}
    assert calls["kind"] == "similarity"
    assert calls["func"] is similarity_jobs.run_similarity
    assert calls["kwargs"]["fase"] == "acquisition"
    assert calls["trial_id"] is None
