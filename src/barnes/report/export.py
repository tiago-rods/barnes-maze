"""Exportação `trials.csv` / `probes.csv` / `probes_complementar.csv` (US-25/US-26).

Função de serviço única: `barnes report trials|probes` (CLI) e `POST /api/report/...`
(assistente web) só chamam estas funções, para as duas saídas nunca divergirem.

- `export_trials_csv`: trials `habituation` e `acquisition`, no esquema do
  `barnes_maze.py`, um `trial_<id>.csv` por trial e o consolidado `trials.csv`.
- `export_probes_csv`: probes no esquema do `probes.csv`, um `probe_<id>.csv` por probe
  e, ao lado, o `probes_complementar.csv` com o palpite da US-26 (nunca dentro do
  `probes.csv`, decisões §4).

Trial que não pode ser exportado sai com a linha vazia e entra em `pendencias`, nunca
some. Grupo vazio é avisado: o `barnes_maze.py` trata qualquer valor diferente de "WT",
inclusive vazio, como mutante.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import psycopg

from barnes.db.export import (
    ExportError,
    get_experiment_group,
    list_trial_ids_by_phase,
    load_export_context,
    load_identity,
)
from barnes.db.probe import get_probe_result
from barnes.report import write_csv
from barnes.report.probes_complementar import (
    PROBES_COMPLEMENTAR_COLUMNS,
    build_probes_complementar_row,
    missing_probes_complementar_row,
)
from barnes.report.probes_csv import PROBES_CSV_ALL_COLUMNS, build_probes_row, missing_probes_row
from barnes.report.trials_csv import TRIALS_CSV_ALL_COLUMNS, build_trials_row, missing_trials_row

EMPTY_GROUP_WARNING = (
    "O experimento não tem grupo: a coluna `group` sai vazia, e o barnes_maze.py trata "
    'qualquer valor diferente de "WT" (inclusive vazio) como mutante. Defina o grupo '
    "antes de exportar (Dashboard ou `barnes report set-group`)."
)


@dataclass(frozen=True)
class Pendencia:
    trial_id: int
    motivo: str


@dataclass(frozen=True)
class ExportOutcome:
    """O que uma exportação gravou e o que ficou pendente.

    Attributes:
        path: Arquivo consolidado (`trials.csv` ou `probes.csv`).
        files: Todos os arquivos gravados, consolidados primeiro.
        count: Linhas exportadas (trials ou probes).
        pendencias: Trials exportados com a linha vazia, com o motivo.
        avisos: Ressalvas que não impedem a exportação (grupo vazio, probe sem análise).
    """

    path: Path
    files: tuple[Path, ...]
    count: int
    pendencias: tuple[Pendencia, ...]
    avisos: tuple[str, ...] = field(default=())


def _group_warnings(conn: psycopg.Connection, experiment_id: int) -> list[str]:
    group = get_experiment_group(conn, experiment_id)
    return [] if group and group.strip() else [EMPTY_GROUP_WARNING]


def export_trials_csv(
    conn: psycopg.Connection, experiment_id: int, *, out_dir: Path, tempo_limite_s: float
) -> ExportOutcome:
    """Grava `trials.csv` e um `trial_<id>.csv` por trial de treino (US-25)."""
    rows: list[tuple[int, dict]] = []
    pendencias: list[Pendencia] = []
    avisos = _group_warnings(conn, experiment_id)
    trial_ids = [
        trial_id
        for phase in ("habituation", "acquisition")
        for trial_id in list_trial_ids_by_phase(conn, experiment_id, phase)
    ]
    for trial_id in trial_ids:
        try:
            row = build_trials_row(
                load_export_context(conn, trial_id), tempo_limite_s=tempo_limite_s
            )
        except ExportError as exc:
            pendencias.append(Pendencia(trial_id, str(exc)))
            row = missing_trials_row(load_identity(conn, trial_id))
        rows.append((trial_id, row))

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    destination = out_dir / "trials.csv"
    write_csv([row for _, row in rows], destination, TRIALS_CSV_ALL_COLUMNS)
    files = [destination]
    for trial_id, row in rows:
        path = out_dir / f"trial_{trial_id}.csv"
        write_csv([row], path, TRIALS_CSV_ALL_COLUMNS)
        files.append(path)
    return ExportOutcome(destination, tuple(files), len(rows), tuple(pendencias), tuple(avisos))


def export_probes_csv(
    conn: psycopg.Connection, experiment_id: int, *, out_dir: Path
) -> ExportOutcome:
    """Grava `probes.csv`, um `probe_<id>.csv` por probe e o `probes_complementar.csv`."""
    rows: list[tuple[int, dict]] = []
    complementar: list[dict] = []
    pendencias: list[Pendencia] = []
    avisos = _group_warnings(conn, experiment_id)
    for probe_number, trial_id in enumerate(list_trial_ids_by_phase(conn, experiment_id, "probe")):
        identity = load_identity(conn, trial_id)
        try:
            row = build_probes_row(load_export_context(conn, trial_id), probe_number=probe_number)
        except ExportError as exc:
            pendencias.append(Pendencia(trial_id, str(exc)))
            row = missing_probes_row(identity, probe_number=probe_number)
        rows.append((trial_id, row))
        stored = get_probe_result(conn, trial_id)
        if stored is None:
            avisos.append(
                f"Probe #{trial_id} sem análise de palpite; rode "
                f"`barnes probe analyze --trial {trial_id}`."
            )
            complementar.append(
                missing_probes_complementar_row(
                    identity, trial_id=trial_id, probe_number=probe_number
                )
            )
        else:
            complementar.append(
                build_probes_complementar_row(identity, stored, probe_number=probe_number)
            )

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    destination = out_dir / "probes.csv"
    write_csv([row for _, row in rows], destination, PROBES_CSV_ALL_COLUMNS)
    extra = out_dir / "probes_complementar.csv"
    write_csv(complementar, extra, PROBES_COMPLEMENTAR_COLUMNS)
    files = [destination, extra]
    for trial_id, row in rows:
        path = out_dir / f"probe_{trial_id}.csv"
        write_csv([row], path, PROBES_CSV_ALL_COLUMNS)
        files.append(path)
    return ExportOutcome(destination, tuple(files), len(rows), tuple(pendencias), tuple(avisos))
