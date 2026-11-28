"""`barnes report concordancia`: relatório de concordância humano-máquina (US-29).

Lê as rodadas que as outras histórias já gravaram em `data/` (`report.concordancia`) e
escreve o Markdown (padrão `docs/relatorio-concordancia.md`) e o JSON ao lado dele. O
banco só é consultado para a marca de fps variável dos trials comparados; sem trial
comparado, ele nem é aberto, e sem banco a seção de fps sai como "não verificada".
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer

from barnes.db.concordancia import trials_fps
from barnes.db.connection import DatabaseConfigError, get_connection
from barnes.provenance import DEFAULT_THRESHOLDS_PATH, thresholds_snapshot
from barnes.report.concordancia import (
    STATUS_LABEL,
    ConcordanceReport,
    SourceRoots,
    collect_sections,
    fps_variable_section,
    render_markdown,
)


def register_concordance_commands(report_app: typer.Typer, command_errors: Callable) -> None:
    """Registra `report concordancia` sem dependência circular com barnes.cli."""

    @report_app.command("concordancia")
    def concordancia(
        saida: Annotated[
            Path, typer.Option("--saida", help="Markdown do relatório; o JSON vai ao lado.")
        ] = Path("docs/relatorio-concordancia.md"),
        dados: Annotated[
            Path, typer.Option("--dados", help="Raiz das rodadas de validação.")
        ] = Path("data"),
        config: Annotated[
            Path, typer.Option(help="YAML de onde vem a versao_definicoes.")
        ] = DEFAULT_THRESHOLDS_PATH,
        dsn: Annotated[str | None, typer.Option(help="DSN; padrão BARNES_DATABASE_URL.")] = None,
    ) -> None:
        """Consolida as validações das US-08/12/13/15/16/17/18/21, sem comparar nada (US-29).

        Uma seção só sai aprovada se a rodada mais recente da fonte for uma comparação
        real aprovada; sem referência humana, sai bloqueada. O status geral só é
        aprovado com todas as seções aprovadas.
        """
        with command_errors():
            snapshot = thresholds_snapshot(config)
            sections = collect_sections(SourceRoots.under(dados))
            compared = any(s.trial_ids or s.trial_keys for s in sections)
            lookup = None
            if compared:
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
                    typer.echo(f"Aviso: fps variável não verificado ({exc}).", err=True)
            report = ConcordanceReport(
                secoes=tuple(sections),
                fps=fps_variable_section(sections, lookup),
                versao_definicoes=snapshot.values.get("versao_definicoes"),
                gerado_em=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
            )
            saida.parent.mkdir(parents=True, exist_ok=True)
            saida.write_text(render_markdown(report), encoding="utf-8")
            json_path = saida.with_suffix(".json")
            json_path.write_text(
                json.dumps(report.as_record(), indent=2, ensure_ascii=False, allow_nan=False)
                + "\n",
                encoding="utf-8",
            )
            typer.echo(
                f"Status geral: {STATUS_LABEL[report.status_geral]}. "
                f"Relatório: {saida} · JSON: {json_path}"
            )
            for section in report.pendencias:
                typer.echo(
                    f"Pendência: {section.historia} — {STATUS_LABEL[section.status]}: "
                    f"{section.motivo}",
                    err=True,
                )
