"""Relatório de concordância humano-máquina (US-29).

As rodadas são gravadas pelas próprias funções que as produzem nas US-08/12/13/15/18/21,
então o teste confere os leitores contra o formato real, não contra uma cópia dele. Os
dados são sintéticos: nenhum valor aqui é validação de laboratório.
"""

from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path

import pytest
from typer.testing import CliRunner

from barnes import cli
from barnes.events.calibration import (
    blocked_round,
    compare_events,
    load_manual_annotations,
    save_round,
)
from barnes.events.sequence import compare_sequence
from barnes.metrics.validation import DistancePair, correlate_distances
from barnes.metrics.validation import blocked_record as distance_blocked
from barnes.report import concordancia_run
from barnes.report.concordancia import (
    ConcordanceReport,
    Section,
    SourceRoots,
    Status,
    TrialFps,
    collect_sections,
    fps_variable_section,
    overall_status,
    render_markdown,
)
from barnes.strategy.agreement import StrategyPair, compute_agreement
from barnes.strategy.classification import SearchStrategy

PROVENANCE = {
    "thresholds": {"encontrar": {"distancia_cm": 3}},
    "hashes": {"config_sha256": "a" * 64},
    "environment": {"python": "synthetic-unit-test"},
}
D3 = {
    "schema_version": 1,
    "trial_id": 7,
    "observer": "Observador sintético — somente teste",
    "source": "Fixture sintética; não é entrega do laboratório",
    "delivered_on": "2026-11-03",
    "time_origin": "intervalo_util",
    "events": [
        {"tipo": "descoberta", "hole_number": 0, "t_s": 2.0},
        {"tipo": "descoberta", "hole_number": 1, "t_s": 4.0},
        {"tipo": "entrada", "hole_number": 1, "t_s": 4.5},
        {"tipo": "entrada", "hole_number": 0, "t_s": 10.0},
    ],
}
runner = CliRunner()


def _manual(tmp_path):
    path = tmp_path / "d3.json"
    path.write_text(json.dumps(D3), encoding="utf-8")
    return load_manual_annotations(path)


def _write(path: Path, record: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    return path


def _pose(data: Path, *, accepted: bool, borda: float = 0.3, name: str = "run-1") -> Path:
    def summary(median, passed=True):
        return {
            "frames": 10,
            "aggregate": {"median_error_body_fraction": median, "median_unbounded": False},
            "passed": passed,
        }

    return _write(
        data / "pose" / "evaluations" / name / "avaliacao.json",
        {
            "schema_version": 1,
            "accepted": accepted,
            "global": summary(0.2),
            "regions": {
                "centro": summary(0.1),
                "borda": summary(borda, borda < 0.5),
                "buraco": summary(0.25),
            },
            "test_trials": ["abc123def456"],
        },
    )


def _calibration(data: Path, manual, kind: str, *, shift: float = 0.0) -> Path:
    automatic = [
        {"tipo": e.tipo, "hole_number": e.hole_number, "t_s": e.t_s + shift} for e in manual.events
    ]
    report = compare_events(manual, automatic, kind=kind)
    path, _ = save_round(report, data / "calibration" / "events", provenance=PROVENANCE)
    return path


def _sequence(data: Path, manual, automatic) -> Path:
    return _write(
        data / "events" / "sequence-a" / "comparacao.json", compare_sequence(manual, automatic)
    )


def _distance(data: Path, factor: float = 1.0, *, name: str = "distance-a") -> Path:
    pairs = [
        DistancePair(11, 100.0, 101.0),
        DistancePair(12, 200.0, 200.0 * factor),
        DistancePair(13, 300.0, 298.0),
        DistancePair(14, 150.0, 152.0 / factor),
    ]
    record = correlate_distances(pairs).as_record()
    return _write(data / "validation" / "distance" / name / "correlacao.json", record)


def _strategy(data: Path, *, subconjunto: str = "avaliacao", agree: bool = True) -> Path:
    categories = [SearchStrategy.SPATIAL, SearchStrategy.SERIAL, SearchStrategy.RANDOM] * 4
    automatic = categories if agree else list(reversed(categories))
    pairs = [
        StrategyPair(20 + i, manual, auto)
        for i, (manual, auto) in enumerate(zip(categories, automatic, strict=True))
    ]
    record = compute_agreement(pairs, subconjunto=subconjunto).as_record()
    return _write(
        data / "validation" / "strategy" / f"agreement-{subconjunto}" / "rodada.json", record
    )


def _all_approved(tmp_path) -> Path:
    data = tmp_path / "data"
    manual = _manual(tmp_path)
    _pose(data, accepted=True)
    _calibration(data, manual, "descoberta")
    _calibration(data, manual, "entrada")
    _sequence(data, manual, [1, 0])
    _distance(data)
    _strategy(data)
    return data


def _by_story(sections):
    return {section.historia: section for section in sections}


def _report(sections, fps=None):
    return ConcordanceReport(
        secoes=tuple(sections),
        fps=fps or fps_variable_section(sections, lambda ids, keys: []),
        versao_definicoes="decisoes-equipe-2026-11-12-sem-G3",
        gerado_em="2026-11-28 12:00 UTC",
    )


# --- Cenário 1: tudo aprovado -------------------------------------------------------------


def test_scenario_1_every_real_round_approved(tmp_path):
    sections = _by_story(collect_sections(SourceRoots.under(_all_approved(tmp_path))))
    for story in ("US-08", "US-12", "US-13", "US-15", "US-18", "US-21"):
        assert sections[story].status is Status.APROVADO, (story, sections[story].motivo)
    assert sections["US-08"].valor == pytest.approx(0.3)  # pior mediana: borda
    assert sections["US-12"].valor == pytest.approx(0.0)
    assert sections["US-15"].valor == pytest.approx(1.0)
    assert sections["US-21"].valor == pytest.approx(1.0)
    assert sections["US-18"].trial_ids == (11, 12, 13, 14)
    # US-16/17 não têm ferramenta de comparação: o resumo não pode sair aprovado.
    assert sections["US-16"].status is Status.BLOQUEADO
    assert overall_status(list(sections.values())) is Status.BLOQUEADO


def test_scenario_1_summary_is_approved_only_when_every_section_is():
    approved = [
        Section(f"US-{n:02d}", "m", "c", 1.0, None, 1.0, Status.APROVADO, "ok")
        for n in (8, 12, 13, 15, 16, 17, 18, 21)
    ]
    report = _report(approved)
    assert report.status_geral is Status.APROVADO
    assert report.pendencias == ()
    markdown = render_markdown(report)
    assert "**Status geral: aprovado.**" in markdown
    assert "Nenhuma: todas as seções aprovadas." in markdown


# --- Cenário 2: pendência com a diferença -------------------------------------------------


def test_scenario_2_failed_round_is_an_open_issue_with_the_gap(tmp_path):
    data = _all_approved(tmp_path)
    for path in (data / "validation" / "distance").glob("*/correlacao.json"):
        path.unlink()
    _distance(data, factor=1.6)
    manual = _manual(tmp_path)
    for path in (data / "calibration" / "events").glob("*"):
        path.unlink()
    _calibration(data, manual, "descoberta", shift=0.6)
    _calibration(data, manual, "entrada")
    sections = collect_sections(SourceRoots.under(data))
    by_story = _by_story(sections)
    distance = by_story["US-18"]
    assert distance.status is Status.PENDENTE
    assert distance.valor < 0.95
    assert distance.diferenca == pytest.approx(distance.valor - 0.95)
    discovery = by_story["US-12"]
    assert discovery.status is Status.PENDENTE
    assert discovery.valor == pytest.approx(0.6)
    assert discovery.diferenca == pytest.approx(0.1)
    report = _report(sections)
    assert report.status_geral is Status.PENDENTE
    markdown = render_markdown(report)
    assert "**US-18** (pendente (reprovado))" in markdown
    assert f"falta {0.95 - distance.valor:.4g}" in markdown
    assert "excede 0.1" in markdown


def test_latest_round_wins_over_an_older_approval(tmp_path):
    data = _all_approved(tmp_path)
    old = next((data / "validation" / "distance").glob("*/correlacao.json"))
    os.utime(old, (1_000_000, 1_000_000))
    _distance(data, factor=1.6, name="distance-b")
    section = _by_story(collect_sections(SourceRoots.under(data)))["US-18"]
    assert section.status is Status.PENDENTE
    assert section.rodadas == 2


# --- Sem referência: bloqueado ------------------------------------------------------------


def test_blocked_rounds_are_reported_as_blocked(tmp_path):
    data = tmp_path / "data"
    save_round(
        blocked_round(trial_id=7, kind="descoberta"),
        data / "calibration" / "events",
        provenance=PROVENANCE,
    )
    _write(
        data / "validation" / "distance" / "distance-a" / "correlacao.json",
        distance_blocked("referência manual de distância não entregue"),
    )
    by_story = _by_story(collect_sections(SourceRoots.under(data)))
    assert by_story["US-12"].status is Status.BLOQUEADO
    assert "bloqueada" in by_story["US-12"].motivo
    assert by_story["US-18"].status is Status.BLOQUEADO
    assert "não entregue" in by_story["US-18"].motivo


def test_strategy_calibration_rounds_never_approve(tmp_path):
    data = tmp_path / "data"
    _strategy(data, subconjunto="calibracao")
    section = _by_story(collect_sections(SourceRoots.under(data)))["US-21"]
    assert section.status is Status.PENDENTE
    assert "subconjunto de avaliação" in section.motivo


# --- Fonte ausente nunca vira aprovado ----------------------------------------------------


def test_missing_sources_are_blocked_never_approved(tmp_path):
    sections = collect_sections(SourceRoots.under(tmp_path / "vazio"))
    assert len(sections) == 8
    assert {s.status for s in sections} == {Status.BLOQUEADO}
    assert all(s.motivo for s in sections)
    assert _report(sections).status_geral is Status.BLOQUEADO


def test_unreadable_or_incoherent_sources_are_blocked(tmp_path):
    data = tmp_path / "data"
    pose = data / "pose" / "evaluations" / "run-x" / "avaliacao.json"
    pose.parent.mkdir(parents=True)
    pose.write_text("{ não é json", encoding="utf-8")
    _write(data / "events" / "sequence-a" / "comparacao.json", {"passed": True, "status": "passed"})
    (data / "calibration" / "events").mkdir(parents=True)
    (data / "calibration" / "events" / "forjada.json").write_text(
        json.dumps({"kind": "descoberta", "status": "passed", "passed": True}), encoding="utf-8"
    )
    by_story = _by_story(collect_sections(SourceRoots.under(data)))
    assert by_story["US-08"].status is Status.BLOQUEADO
    assert by_story["US-15"].status is Status.BLOQUEADO
    assert by_story["US-12"].status is Status.BLOQUEADO
    assert "inválido" in by_story["US-12"].motivo


def test_rejected_pose_evaluation_with_missing_predictions_is_pending(tmp_path):
    data = tmp_path / "data"
    path = _pose(data, accepted=False, borda=0.6)
    document = json.loads(path.read_text(encoding="utf-8"))
    document["regions"]["borda"]["aggregate"] = {
        "median_error_body_fraction": None,
        "median_unbounded": True,
    }
    path.write_text(json.dumps(document), encoding="utf-8")
    section = _by_story(collect_sections(SourceRoots.under(data)))["US-08"]
    assert section.status is Status.PENDENTE
    assert section.valor is None
    assert "erro infinito" in section.motivo


# --- Cenário 3: fps variável --------------------------------------------------------------


def test_scenario_3_variable_fps_trials_get_their_own_section(tmp_path):
    sections = collect_sections(SourceRoots.under(_all_approved(tmp_path)))
    rows = [
        TrialFps(7, "calib.mp4", "000000000007", True),
        TrialFps(12, "dist.mp4", "000000000012", False),
        TrialFps(99, "pose.mp4", "abc123def456", True),
    ]
    fps = fps_variable_section(sections, lambda ids, keys: rows)
    assert fps.verificado
    assert fps.comparados == 3
    assert [(t.trial_id, t.historias) for t in fps.trials] == [
        (7, ("US-12", "US-13", "US-15")),
        (99, ("US-08",)),
    ]
    markdown = render_markdown(_report(sections, fps))
    section = markdown.split("## Trials com fps variável")[1]
    assert "pressupõem fps constante" in section
    assert "| #7 | calib.mp4 | US-12, US-13, US-15 |" in section
    assert "#12" not in section


def test_fps_not_verified_without_database(tmp_path):
    sections = collect_sections(SourceRoots.under(_all_approved(tmp_path)))
    fps = fps_variable_section(sections, None)
    assert not fps.verificado
    assert "Não verificado" in render_markdown(_report(sections, fps))


def test_no_compared_trial_needs_no_lookup(tmp_path):
    sections = collect_sections(SourceRoots.under(tmp_path / "vazio"))
    fps = fps_variable_section(sections, None)
    assert fps.verificado and fps.comparados == 0


# --- Formato e declarações ----------------------------------------------------------------


def test_markdown_declares_definitions_g3_and_uncalibrated_thresholds(tmp_path):
    markdown = render_markdown(_report(collect_sections(SourceRoots.under(tmp_path / "vazio"))))
    assert "decisoes-equipe-2026-11-12-sem-G3" in markdown
    assert "O portão G3 não foi fechado" in markdown
    assert "Nenhum limiar foi calibrado contra anotação humana" in markdown
    assert "SCRUM-308" in markdown
    table = [line for line in markdown.splitlines() if line.startswith("| US-")]
    assert len(table) == 8
    # Os critérios com |erro| não podem quebrar as colunas da tabela.
    assert all(line.replace("\\|", "").count("|") == 7 for line in table)


def test_record_is_json_with_every_section(tmp_path):
    record = _report(collect_sections(SourceRoots.under(_all_approved(tmp_path)))).as_record()
    loaded = json.loads(json.dumps(record, allow_nan=False))
    assert loaded["status_geral"] == "bloqueado"
    assert loaded["g3_fechado"] is False
    assert loaded["limiares_calibrados_contra_anotacao_humana"] is False
    assert [s["historia"] for s in loaded["secoes"]] == [
        "US-08",
        "US-12",
        "US-13",
        "US-15",
        "US-16",
        "US-17",
        "US-18",
        "US-21",
    ]
    assert loaded["pendencias"] == ["US-16", "US-17"]


# --- CLI ----------------------------------------------------------------------------------


def test_cli_writes_markdown_and_json_without_touching_the_database(tmp_path, monkeypatch):
    def no_database(*args, **kwargs):
        raise AssertionError("sem trial comparado, o banco não é aberto")

    monkeypatch.setattr(concordancia_run, "get_connection", no_database)
    out = tmp_path / "docs" / "relatorio.md"
    result = runner.invoke(
        cli.app,
        ["report", "concordancia", "--dados", str(tmp_path / "vazio"), "--saida", str(out)],
    )
    assert result.exit_code == 0, result.output
    assert "Status geral: bloqueado" in result.output
    assert out.is_file()
    record = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    assert record["status_geral"] == "bloqueado"


def test_cli_looks_up_variable_fps_for_compared_trials(tmp_path, monkeypatch):
    data = _all_approved(tmp_path)
    monkeypatch.setattr(
        concordancia_run, "get_connection", lambda dsn=None: contextlib.nullcontext(object())
    )
    monkeypatch.setattr(
        concordancia_run,
        "trials_fps",
        lambda conn, ids, keys: [TrialFps(13, "v13.mp4", "x" * 12, True)],
    )
    out = tmp_path / "relatorio.md"
    result = runner.invoke(
        cli.app, ["report", "concordancia", "--dados", str(data), "--saida", str(out)]
    )
    assert result.exit_code == 0, result.output
    assert "| #13 | v13.mp4 | US-18 |" in out.read_text(encoding="utf-8")
