"""`barnes report concordancia`: relatório de concordância humano-máquina (US-29).

Só orquestra: `report.concordancia_run.build_concordance` lê as rodadas que as outras
histórias já gravaram em `data/` e `write_concordance` escreve o Markdown (padrão
`docs/relatorio-concordancia.md`) e o JSON ao lado dele. O banco só é consultado para a
marca de fps variável dos trials comparados; sem trial comparado, ele nem é aberto, e sem
banco a seção de fps sai como "não verificada".
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from barnes.provenance import DEFAULT_THRESHOLDS_PATH
from barnes.report.concordancia import STATUS_LABEL
from barnes.report.concordancia_run import build_concordance, write_concordance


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
            report, avisos = build_concordance(dados=dados, config=config, dsn=dsn)
            for aviso in avisos:
                typer.echo(f"Aviso: {aviso}", err=True)
            md_path, json_path = write_concordance(report, saida)
            typer.echo(
                f"Status geral: {STATUS_LABEL[report.status_geral]}. "
                f"Relatório: {md_path} · JSON: {json_path}"
            )
            for section in report.pendencias:
                typer.echo(
                    f"Pendência: {section.historia} — {STATUS_LABEL[section.status]}: "
                    f"{section.motivo}",
                    err=True,
                )
