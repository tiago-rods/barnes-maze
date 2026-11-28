"""Persistência e leitura da análise do probe trial (US-26, migração 0015).

- `historical_target`: o alvo histórico do probe (RN06, SCRUM-294), lido do último trial
  `acquisition` do mesmo experimento anterior ao probe, com a montagem e a rotação
  DESSE trial.
- `insert_probe_result` / `get_probe_result` / `list_probe_results`: a tabela
  `resultado_probe`, uma linha por trial, por execução, como `trial_results` (US-27).

Os repositórios não fazem commit: execução e resultado entram na mesma transação, que
é do chamador (`barnes probe analyze`, job web `trial_metrics`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import psycopg

from barnes.db.maze_configs import get_maze_config
from barnes.events.probe import HistoricalTarget, ProbeAnalysisError, ProbeResult
from barnes.geometry.reference_frame import (
    hole_to_room_angle,
    require_rotations,
    target_hole_for_trial,
)
from barnes.metrics.phase import is_probe_trial


def historical_target(conn: psycopg.Connection, probe_trial_id: int) -> HistoricalTarget:
    """Posição na sala do alvo do último treino antes do probe (RN06).

    O último treino é o trial `acquisition` do mesmo experimento (1 experimento = 1
    animal) com o maior `(day_number, trial_number_in_day)` anterior ao do probe. O
    ângulo na sala vem da montagem e da rotação desse trial: o buraco que ocupava o
    alvo nele (`target_hole_for_trial`) convertido para a sala (`hole_to_room_angle`).
    Nunca o alvo da montagem do probe nem um valor fixo.

    Raises:
        ProbeAnalysisError: Trial inexistente, que não é probe, ou sem treino anterior.
        MissingRotationError: O trial de treino não tem rotação registrada.
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT experiment_id, phase, day_number, trial_number_in_day FROM trials "
            "WHERE id = %s",
            (probe_trial_id,),
        )
        row = cur.fetchone()
        if row is None:
            raise ProbeAnalysisError(f"Trial {probe_trial_id} não encontrado.")
        experiment_id, phase, day, number = row
        if not is_probe_trial(phase):
            raise ProbeAnalysisError(
                f"Trial #{probe_trial_id} é da fase '{phase}', não 'probe': a análise de "
                "palpite só vale para o probe trial (US-26 RN05)."
            )
        cur.execute(
            """
            SELECT id, maze_config_id, rotation_deg FROM trials
            WHERE experiment_id = %s AND phase = 'acquisition'
              AND (day_number, trial_number_in_day) < (%s, %s)
            ORDER BY day_number DESC, trial_number_in_day DESC, id DESC
            LIMIT 1
            """,
            (experiment_id, day, number),
        )
        training = cur.fetchone()
    if training is None:
        raise ProbeAnalysisError(
            f"Probe #{probe_trial_id}: o animal não tem trial de treino (acquisition) antes "
            f"do probe (dia {day}, trial {number}). Sem treino anterior não há alvo "
            "histórico: a análise de palpite não é feita (US-26 RN06)."
        )
    treino_id, maze_config_id, rotation = training
    rotation_deg = require_rotations({treino_id: rotation})[treino_id]
    geometry = get_maze_config(conn, maze_config_id)
    hole = target_hole_for_trial(geometry, rotation_deg=rotation_deg)
    return HistoricalTarget(
        treino_trial_id=treino_id,
        treino_maze_config_id=maze_config_id,
        treino_rotation_deg=rotation_deg,
        treino_buraco_platform=hole,
        angulo_deg_room=hole_to_room_angle(geometry, hole, rotation_deg=rotation_deg),
    )


def insert_probe_result(
    conn: psycopg.Connection,
    trial_id: int,
    *,
    execucao_id: int,
    result: ProbeResult,
    calculated_at: datetime,
) -> int:
    """Grava a análise de um probe (SCRUM-299). Não faz commit.

    Raises:
        psycopg.errors.ForeignKeyViolation: Execução inexistente ou de outro trial.
        psycopg.errors.RaiseException: O trial não é probe, ou o alvo não veio de um
            treino do mesmo experimento (gatilho da 0015).
    """
    guess = result.palpite
    region = result.regiao
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO resultado_probe (
                trial_id, execucao_id, treino_trial_id, alvo_angulo_deg_room,
                alvo_buraco_platform, primary_guess_buraco_platform,
                primary_guess_angulo_deg_room, primary_guess_t_s, correct_guess,
                regiao_tipo, regiao_largura_graus, tempo_regiao_s, tempo_observado_s,
                checagens_regiao, checagens_total, calculated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                trial_id,
                execucao_id,
                result.alvo.treino_trial_id,
                result.alvo.angulo_deg_room,
                guess.alvo_buraco_platform,
                guess.primary_guess_buraco_platform,
                guess.primary_guess_angulo_deg_room,
                guess.primary_guess_t_s,
                guess.correct_guess,
                result.params.regiao_alvo_tipo.value,
                result.params.regiao_alvo_largura_graus,
                region.tempo_regiao_s,
                region.tempo_regiao_s + region.tempo_fora_s,
                result.checagens_regiao,
                result.checagens_total,
                calculated_at,
            ),
        )
        return cur.fetchone()[0]


@dataclass(frozen=True)
class StoredProbeResult:
    """Linha de `resultado_probe`."""

    id: int
    trial_id: int
    execucao_id: int
    treino_trial_id: int
    alvo_angulo_deg_room: float
    alvo_buraco_platform: int
    primary_guess_buraco_platform: int | None
    primary_guess_angulo_deg_room: float | None
    primary_guess_t_s: float | None
    correct_guess: bool | None
    regiao_tipo: str
    regiao_largura_graus: float
    tempo_regiao_s: float
    tempo_observado_s: float
    checagens_regiao: int
    checagens_total: int
    calculated_at: datetime

    @property
    def fracao_tempo_regiao(self) -> float | None:
        """Fração do tempo com pose passada na região; `None` sem tempo observado."""
        if self.tempo_observado_s == 0:
            return None
        return self.tempo_regiao_s / self.tempo_observado_s


_COLUMNS = (
    "id, trial_id, execucao_id, treino_trial_id, alvo_angulo_deg_room, alvo_buraco_platform, "
    "primary_guess_buraco_platform, primary_guess_angulo_deg_room, primary_guess_t_s, "
    "correct_guess, regiao_tipo, regiao_largura_graus, tempo_regiao_s, tempo_observado_s, "
    "checagens_regiao, checagens_total, calculated_at"
)


def get_probe_result(conn: psycopg.Connection, trial_id: int) -> StoredProbeResult | None:
    """Resultado atual (mais recente) do probe, ou `None` se nunca analisado."""
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT {_COLUMNS} FROM resultado_probe WHERE trial_id = %s "
            "ORDER BY calculated_at DESC, id DESC LIMIT 1",
            (trial_id,),
        )
        row = cur.fetchone()
    return None if row is None else StoredProbeResult(*row)
