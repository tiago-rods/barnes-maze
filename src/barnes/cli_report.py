from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from barnes.db.connection import get_connection
from barnes.db.export import set_experiment_group
from barnes.metrics.latency import load_time_limit
from barnes.report.export import ExportOutcome, export_probes_csv, export_trials_csv


def _report(outcome: ExportOutcome) -> None:
    """Mensagens comuns: avisos e pendências; código 2 se houver pendência."""
    for aviso in outcome.avisos:
        typer.echo(f"Aviso: {aviso}", err=True)
    for pendencia in outcome.pendencias:
        typer.echo(f"Pendência: trial #{pendencia.trial_id}: {pendencia.motivo}", err=True)
    if outcome.pendencias:
        raise typer.Exit(code=2)


def register_report_commands(report_app: typer.Typer, command_errors: Callable) -> None:
    @report_app.command("set-group")
    def set_group(
        experiment_id: Annotated[int, typer.Option(help="Id do experimento.")],
        group: Annotated[str, typer.Option(help='Rótulo do grupo (ex.: "WT").')],
        dsn: Annotated[str | None, typer.Option(help="DSN; padrão BARNES_DATABASE_URL.")] = None,
    ) -> None:
        """Registra o grupo experimental usado na coluna `group` do trials.csv (US-25)."""
        with command_errors():
            with get_connection(dsn) as conn:
                set_experiment_group(conn, experiment_id, group)
            typer.echo(f"Experimento #{experiment_id}: grupo definido como {group!r}.")

    @report_app.command("trials")
    def export_trials(
        experiment_id: Annotated[int, typer.Option(help="Id do experimento.")],
        out: Annotated[Path, typer.Option(help="Diretório de saída.")] = Path("data/processed"),
        tempo_limite_s: Annotated[
            float | None, typer.Option(help="Tempo limite do trial; padrão: configs/default.yaml.")
        ] = None,
        config: Annotated[Path, typer.Option(help="YAML com trial.tempo_limite_s.")] = Path(
            "configs/default.yaml"
        ),
        dsn: Annotated[str | None, typer.Option(help="DSN; padrão BARNES_DATABASE_URL.")] = None,
    ) -> None:
        """Exporta trials.csv (acquisition/habituation) no esquema do laboratório (US-25)."""
        with command_errors():
            limite = tempo_limite_s if tempo_limite_s is not None else load_time_limit(config)
            with get_connection(dsn) as conn:
                outcome = export_trials_csv(
                    conn, experiment_id, out_dir=out, tempo_limite_s=limite
                )
            typer.echo(f"{outcome.count} trial(s) exportado(s) em {outcome.path}.")
            _report(outcome)

    @report_app.command("probes")
    def export_probes(
        experiment_id: Annotated[int, typer.Option(help="Id do experimento.")],
        out: Annotated[Path, typer.Option(help="Diretório de saída.")] = Path("data/processed"),
        dsn: Annotated[str | None, typer.Option(help="DSN; padrão BARNES_DATABASE_URL.")] = None,
    ) -> None:
        """Exporta probes.csv (US-25) e probes_complementar.csv (palpite, US-26).

        O complementar nunca entra no probes.csv, que segue só o esquema lido pelo
        `barnes_maze.py`. Probe sem `barnes probe analyze` sai com a linha vazia no
        complementar e um aviso; isso não muda o código de saída do probes.csv.
        """
        with command_errors():
            with get_connection(dsn) as conn:
                outcome = export_probes_csv(conn, experiment_id, out_dir=out)
            typer.echo(f"{outcome.count} probe(s) exportado(s) em {outcome.path}.")
            typer.echo(f"Palpites (US-26) em {outcome.path.parent / 'probes_complementar.csv'}.")
            _report(outcome)
