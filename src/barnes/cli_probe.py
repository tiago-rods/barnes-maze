"""`barnes probe analyze`: palpite, acerto e região-alvo de um probe trial (US-26).

`compute_probe` junta as entradas e chama o cálculo puro (`events.probe.analyze_probe`):

1. a série do probe, já conferida (`cli_events.load_trajectory_inputs`), sem abrir o
   vídeo;
2. o alvo histórico do último treino (`db.probe.historical_target`, RN06), nunca o
   alvo da montagem do probe;
3. as entradas E da execução `events enter` mais recente do probe, montadas na
   sequência da US-15 com o alvo histórico como "alvo";
4. a rotação do probe (`require_rotations`) para converter buracos e trajetória para
   o referencial da sala.

O comando grava a execução e o resultado na mesma transação (US-27), e o job web
`trial_metrics` reaproveita `compute_probe` para trials de probe.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any
from uuid import uuid4

import numpy as np
import typer

from barnes.cli_events import EventInputs, load_trajectory_inputs
from barnes.db.connection import get_connection
from barnes.db.executions import record_processing_execution
from barnes.db.hole_events import list_hole_events
from barnes.db.longitudinal import latest_entry_execution_id
from barnes.db.probe import historical_target, insert_probe_result
from barnes.db.trials import get_trial_rotations
from barnes.events.entry import EntryEvent
from barnes.events.probe import (
    ProbeAnalysisError,
    ProbeResult,
    analyze_probe,
    load_probe_params,
)
from barnes.events.sequence import SequenceItem, build_sequence
from barnes.geometry.reference_frame import (
    positions_to_room,
    require_rotations,
    room_angle_to_hole,
)
from barnes.metrics.latency import DEFAULT_DISTANCE_POINT
from barnes.metrics.phase import is_probe_trial
from barnes.pose.dataset import file_sha256, git_revision_record
from barnes.pose.trajectory import read_metadata
from barnes.provenance import (
    DEFAULT_THRESHOLDS_PATH,
    PACKAGE_DIR,
    GitState,
    thresholds_snapshot,
)

PROBE_COMMAND = "probe analyze"


@dataclass(frozen=True)
class ProbeComputation:
    """Resultado da análise e o que o audita."""

    result: ProbeResult
    inputs: EventInputs
    rotation_deg: float
    entry_execucao_id: int
    sequence: tuple[SequenceItem, ...]
    avisos: tuple[str, ...]

    def as_record(self) -> dict[str, Any]:
        return {
            **self.result.as_record(),
            "rotation_deg_probe": self.rotation_deg,
            "entrada_execucao_id": self.entry_execucao_id,
            "sequencia": [
                {
                    "ordem": item.ordem,
                    "buraco_platform": item.buraco_platform,
                    "angulo_deg_room": item.angulo_deg_room,
                    "inicio_s": item.inicio_s,
                    "alvo_historico": item.alvo,
                }
                for item in self.sequence
            ],
            "avisos": [*self.result.avisos, *self.avisos],
        }


def _entries(conn, trial_id: int) -> tuple[int, list[EntryEvent]]:
    execucao_id = latest_entry_execution_id(conn, trial_id)
    if execucao_id is None:
        raise ProbeAnalysisError(
            f"Probe #{trial_id}: rode `barnes events enter --trial {trial_id}` primeiro. O "
            "palpite é a primeira entrada (E) da sequência da US-15."
        )
    events = [
        event
        for event in list_hole_events(conn, trial_id=trial_id, execucao_id=execucao_id)
        if event.tipo == "entrada"
    ]
    try:
        entries = [
            EntryEvent(**{**event.details, "issues": tuple(event.details.get("issues", ()))})
            for event in events
        ]
    except TypeError as exc:
        raise ProbeAnalysisError(
            f"Probe #{trial_id}: a execução #{execucao_id} tem entradas sem os detalhes da "
            "US-13/14. Rode `barnes events enter` de novo."
        ) from exc
    return execucao_id, entries


def compute_probe(
    trial_id: int,
    dsn: str | None,
    config_path: Path = DEFAULT_THRESHOLDS_PATH,
    *,
    inputs: EventInputs | None = None,
) -> ProbeComputation:
    """Análise completa de um probe trial (Cenários 1, 2 e 4), sem gravar nada.

    Raises:
        ProbeAnalysisError: O trial não é probe, não há treino anterior ou faltam as
            entradas (`events enter`).
        MissingRotationError: Probe ou treino sem rotação registrada.
        ProbeConfigError: Seção `probe` inválida.
    """
    params = load_probe_params(config_path)
    if inputs is None:
        inputs = load_trajectory_inputs(trial_id, dsn)
    if not is_probe_trial(inputs.trial.phase):
        raise ProbeAnalysisError(
            f"Trial #{trial_id} é da fase '{inputs.trial.phase}', não 'probe': a análise de "
            "palpite só vale para o probe trial (US-26 RN05)."
        )
    with get_connection(dsn) as conn:
        target = historical_target(conn, trial_id)
        rotation = require_rotations(get_trial_rotations(conn, [trial_id]))[trial_id]
        entry_execucao_id, entries = _entries(conn, trial_id)

    geometry = inputs.geometry
    target_hole = room_angle_to_hole(geometry, target.angulo_deg_room, rotation_deg=rotation)
    sequence = tuple(
        build_sequence(
            entries, geometry=geometry, rotation_deg=rotation, target_hole_number=target_hole
        )
    )
    table = inputs.table
    ponto = DEFAULT_DISTANCE_POINT
    valid = table.column(f"{ponto}_valido").to_numpy().astype(bool)
    x = np.where(valid, table.column(f"{ponto}_x_cm_image").to_numpy(), np.nan)
    y = np.where(valid, table.column(f"{ponto}_y_cm_image").to_numpy(), np.nan)
    x_room, y_room = positions_to_room(geometry, rotation, x, y, cm_per_px=inputs.cm_per_px)
    result = analyze_probe(
        sequence=sequence,
        t_s=table.column("t_s").to_numpy(),
        x_cm_room=x_room,
        y_cm_room=y_room,
        target=target,
        target_hole_platform=target_hole,
        params=params,
    )
    avisos: list[str] = []
    marked = [hole.hole_number for hole in geometry.holes if hole.is_target]
    if marked and marked != [target_hole]:
        avisos.append(
            f"A montagem do probe marca o buraco {marked} como alvo; a análise usa o alvo "
            f"histórico do trial de treino #{target.treino_trial_id}, que no probe é o buraco "
            f"{target_hole} (US-26 RN06)."
        )
    return ProbeComputation(
        result=result,
        inputs=inputs,
        rotation_deg=rotation,
        entry_execucao_id=entry_execucao_id,
        sequence=sequence,
        avisos=tuple(avisos),
    )


def register_probe_commands(app: typer.Typer, command_errors: Callable) -> None:
    """Registra `probe analyze` sem dependência circular com barnes.cli."""

    @app.command("analyze")
    def analyze(
        trial: Annotated[int, typer.Option("--trial", min=1, help="Id do probe trial.")],
        config: Annotated[
            Path, typer.Option(help="YAML com a seção probe.")
        ] = DEFAULT_THRESHOLDS_PATH,
        out: Annotated[Path, typer.Option(help="Diretório das execuções.")] = Path("data/probe"),
        dsn: Annotated[str | None, typer.Option(help="DSN; padrão BARNES_DATABASE_URL.")] = None,
    ) -> None:
        """Palpite (1º buraco checado), acerto e tempo na região-alvo de um probe (US-26).

        O alvo é o do último treino do animal, no referencial da sala, nunca o da
        montagem do probe. Execução e resultado entram juntos no banco (US-27).
        """
        started_at = datetime.now(UTC)
        with command_errors():
            snapshot = thresholds_snapshot(config)
            computation = compute_probe(trial, dsn, config)
            inputs = computation.inputs
            meta = read_metadata(inputs.table)
            source = git_revision_record(PACKAGE_DIR)
            git = GitState.from_record(source)
            report = {
                "schema_version": 1,
                "trial_id": trial,
                "created_at": started_at.isoformat(),
                "units": {"time": "s", "angle": "deg_room"},
                "referencial": "sala",
                **computation.as_record(),
            }
            parameters = {
                "comando": PROBE_COMMAND,
                "config": str(config),
                "trajectory": str(inputs.trial.trajectory_path),
                "trajectory_sha256": inputs.trajectory_sha256,
                "trajectory_execucao_id": meta["execucao_id"],
                "entrada_execucao_id": computation.entry_execucao_id,
                "treino_trial_id": computation.result.alvo.treino_trial_id,
            }
            if file_sha256(inputs.trial.trajectory_path) != inputs.trajectory_sha256:
                raise ValueError("A trajetória mudou durante o cálculo; rode de novo.")
            if file_sha256(Path(snapshot.path)) != snapshot.sha256:
                raise ValueError("O YAML mudou durante o cálculo; rode de novo.")

            directory = out / f"probe-{uuid4().hex}"
            directory.mkdir(parents=True, exist_ok=False)
            try:
                with get_connection(dsn) as conn:
                    # Execução e resultado na mesma transação: nunca um sem o outro (US-27).
                    execucao_id = record_processing_execution(
                        conn,
                        trial_id=trial,
                        maze_config_id=inputs.trial.maze_config_id,
                        parameters=parameters,
                        thresholds=snapshot,
                        git=git,
                        video_hash=inputs.trial.content_hash,
                        started_at=started_at,
                        duration_seconds=(datetime.now(UTC) - started_at).total_seconds(),
                        artifact_path=str(directory),
                        metadata={"source": source, "probe": report},
                    )
                    insert_probe_result(
                        conn,
                        trial,
                        execucao_id=execucao_id,
                        result=computation.result,
                        calculated_at=datetime.now(UTC),
                    )
                    report["execucao_id"] = execucao_id
                    with (directory / "probe.json").open("x", encoding="utf-8") as stream:
                        json.dump(report, stream, indent=2, ensure_ascii=False, allow_nan=False)
            except BaseException:
                (directory / "probe.json").unlink(missing_ok=True)
                directory.rmdir()
                raise

            guess = computation.result.palpite
            region = computation.result.regiao
            typer.echo(
                json.dumps(
                    {
                        "trial_id": trial,
                        "execucao_id": execucao_id,
                        "treino_trial_id": computation.result.alvo.treino_trial_id,
                        "alvo_angulo_deg_room": computation.result.alvo.angulo_deg_room,
                        "alvo_buraco_platform": guess.alvo_buraco_platform,
                        "primary_guess": asdict(guess),
                        "tempo_regiao_s": region.tempo_regiao_s,
                        "fracao_regiao": region.fracao_regiao,
                        "checagens_regiao": computation.result.checagens_regiao,
                        "checagens_total": computation.result.checagens_total,
                        "artefato": str(directory / "probe.json"),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            for aviso in [*computation.result.avisos, *computation.avisos]:
                typer.echo(f"Aviso: {aviso}", err=True)
            if not git.reproducible:
                typer.echo(f"Aviso: execução #{execucao_id} registrada sem commit limpo.", err=True)
