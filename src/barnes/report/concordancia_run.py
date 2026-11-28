"""Serviço do relatório de concordância (US-29): monta e grava, para a CLI e a web.

`barnes report concordancia` (padrão `docs/relatorio-concordancia.md`, versionado) e
`POST /api/report/concordancia` (sempre em `data/reports/concordancia/`, nunca em
`docs/`) chamam estas duas funções. O cálculo continua em `report.concordancia`; aqui
só se juntam as fontes, a marca de fps do banco e a `versao_definicoes`.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from barnes.db.concordancia import trials_fps
from barnes.db.connection import DatabaseConfigError, get_connection
from barnes.provenance import thresholds_snapshot
from barnes.report.concordancia import (
    ConcordanceReport,
    SourceRoots,
    collect_sections,
    fps_variable_section,
    render_markdown,
)

WEB_OUTPUT = Path("data/reports/concordancia/relatorio-concordancia.md")


def build_concordance(
    *, dados: Path, config: Path, dsn: str | None = None
) -> tuple[ConcordanceReport, tuple[str, ...]]:
    """Lê as rodadas já gravadas em `dados` e monta o relatório (não compara nada).

    O banco só é consultado se algum trial entrou em comparação; sem banco, a seção de
    fps sai "não verificada" e o motivo volta nos avisos.

    Returns:
        O relatório e os avisos.
    """
    snapshot = thresholds_snapshot(config)
    sections = collect_sections(SourceRoots.under(dados))
    avisos: list[str] = []
    lookup = None
    if any(s.trial_ids or s.trial_keys for s in sections):
        try:
            with get_connection(dsn) as conn:
                found = trials_fps(
                    conn,
                    tuple(sorted({i for s in sections for i in s.trial_ids})),
                    tuple(sorted({k for s in sections for k in s.trial_keys})),
                )

            def lookup(ids, keys, found=found):
                return found

        except DatabaseConfigError as exc:
            avisos.append(f"fps variável não verificado ({exc}).")
    report = ConcordanceReport(
        secoes=tuple(sections),
        fps=fps_variable_section(sections, lookup),
        versao_definicoes=snapshot.values.get("versao_definicoes"),
        gerado_em=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
    )
    return report, tuple(avisos)


def write_concordance(report: ConcordanceReport, saida: Path) -> tuple[Path, Path]:
    """Grava o Markdown em `saida` e o JSON ao lado; devolve os dois caminhos."""
    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(render_markdown(report), encoding="utf-8")
    json_path = saida.with_suffix(".json")
    json_path.write_text(
        json.dumps(report.as_record(), indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return saida, json_path
