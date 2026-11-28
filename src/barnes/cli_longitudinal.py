"""`barnes longitudinal similarity`: matriz DTW entre trajetórias, sob demanda (US-24).

Só orquestra: o cálculo é `barnes.longitudinal.run.compute_similarity`, a mesma função
do job web. Grava só arquivos (`matriz.csv`, `manifesto.json`, `heatmap.png`); nada no
banco (RN05).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from barnes.longitudinal.run import compute_similarity
from barnes.provenance import DEFAULT_THRESHOLDS_PATH


def parse_trial_ids(raw: str | None) -> list[int] | None:
    """`"3,5,8"` → `[3, 5, 8]`; vazio → `None`."""
    if raw is None or not raw.strip():
        return None
    try:
        ids = [int(part) for part in raw.split(",") if part.strip()]
    except ValueError as exc:
        raise ValueError(
            f"--trials deve ser uma lista de ids separados por vírgula: {raw!r}."
        ) from exc
    if len(set(ids)) != len(ids):
        raise ValueError(f"--trials tem ids repetidos: {raw!r}.")
    return ids


def register_longitudinal_commands(app: typer.Typer, command_errors: Callable) -> None:
    """Registra `longitudinal similarity` sem dependência circular com barnes.cli."""

    @app.command("similarity")
    def similarity(
        experiment_id: Annotated[
            int | None, typer.Option("--experiment-id", min=1, help="Experimento (animal).")
        ] = None,
        trials: Annotated[
            str | None, typer.Option("--trials", help="Ids separados por vírgula, ex.: 3,5,8.")
        ] = None,
        fase: Annotated[
            str | None,
            typer.Option("--fase", help="habituation | acquisition | probe (padrão: todas)."),
        ] = None,
        saida: Annotated[
            Path, typer.Option("--saida", help="Diretório das rodadas.")
        ] = Path("data/reports/similarity"),
        config: Annotated[
            Path, typer.Option(help="YAML com a seção longitudinal.")
        ] = DEFAULT_THRESHOLDS_PATH,
        dsn: Annotated[str | None, typer.Option(help="DSN; padrão BARNES_DATABASE_URL.")] = None,
    ) -> None:
        """Matriz de similaridade DTW entre trajetórias, no referencial da sala (US-24).

        Só roda quando pedido: nenhum outro comando nem job do pipeline a calcula.
        Trials com qualidade de pose insuficiente, sem série válida ou sem a entrada
        no alvo avaliada (`events enter`) ficam fora, com o motivo no manifesto.
        """
        with command_errors():
            run = compute_similarity(
                experiment_id=experiment_id,
                trial_ids=parse_trial_ids(trials),
                fase=fase,
                saida=saida,
                config=config,
                dsn=dsn,
            )
            typer.echo(run.resumo)
            for aviso in run.avisos:
                typer.echo(f"Aviso: {aviso}", err=True)
            for entry in run.excluidos:
                typer.echo(f"Excluído: trial #{entry['trial_id']} — {entry['motivo']}", err=True)
