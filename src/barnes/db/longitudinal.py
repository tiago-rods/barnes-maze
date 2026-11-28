"""Leitura do conjunto de trials comparado pela similaridade de trajetórias (US-24).

Só consulta: a similaridade não grava nada no banco (sem migração). As trajetórias em
si são lidas e conferidas pela CLI (`cli_events.load_trajectory_inputs`, as mesmas
checagens de identidade, escala, FPS e recorte das métricas). Daqui saem:

- os trials do conjunto (experimento e fase, ou ids), com animal, sessão, rotação e a
  marca de qualidade de pose da VIEW `qualidade_pose` (US-10 RN06);
- o instante E da entrada no buraco-alvo, lido de `evento_buraco` da execução
  `events enter` mais recente do trial. Sem nenhuma execução dessas, a entrada é
  "não avaliada", o que é diferente de "não entrou" (US-16).
"""

from __future__ import annotations

from dataclasses import dataclass

import psycopg

PHASES = ("habituation", "acquisition", "probe")
ENTRY_COMMAND = "events enter"


@dataclass(frozen=True)
class SimilarityTrial:
    """Um trial do conjunto, com o que a comparação precisa saber antes de ler a série.

    Attributes:
        trial_id: `trials.id`.
        experiment_id: Experimento (1 experimento = 1 animal).
        animal: Nome do sujeito (`subjects.name`), se cadastrado.
        sessao: Dia (`trials.day_number`), a sessão da VIEW `sessao`.
        trial_no_dia: `trials.trial_number_in_day`.
        fase: `trials.phase`.
        maze_config_id: Montagem do trial.
        rotation_deg: Rotação registrada; `None` = não registrada (a CLI recusa via
            `require_rotations`, nunca assume 0°).
        qualidade_pose: Marca da VIEW `qualidade_pose`; `None` = não avaliada.
    """

    trial_id: int
    experiment_id: int
    animal: str | None
    sessao: int
    trial_no_dia: int
    fase: str
    maze_config_id: int
    rotation_deg: float | None
    qualidade_pose: str | None


def list_similarity_trials(
    conn: psycopg.Connection,
    *,
    experiment_id: int | None = None,
    phase: str | None = None,
    trial_ids: list[int] | None = None,
) -> list[SimilarityTrial]:
    """Trials do conjunto, ordenados por animal, sessão, trial do dia e id.

    Args:
        conn: Conexão aberta.
        experiment_id: Filtra pelo experimento.
        phase: Filtra pela fase (`habituation`, `acquisition`, `probe`).
        trial_ids: Filtra pelos ids. Todos precisam existir (e respeitar os outros
            filtros): um id ausente é erro, nunca descartado em silêncio.

    Raises:
        ValueError: Nenhum filtro, fase desconhecida, ids inválidos ou fora do
            conjunto pedido.
    """
    if experiment_id is None and not trial_ids:
        raise ValueError("Informe o experimento ou a lista de trials a comparar.")
    if phase is not None and phase not in PHASES:
        raise ValueError(f"Fase '{phase}' desconhecida; use uma de {', '.join(PHASES)}.")
    if trial_ids is not None and any(
        isinstance(i, bool) or not isinstance(i, int) or i < 1 for i in trial_ids
    ):
        raise ValueError("Ids de trial devem ser inteiros positivos.")
    query = """
        SELECT t.id, t.experiment_id, s.name, t.day_number, t.trial_number_in_day, t.phase,
               t.maze_config_id, t.rotation_deg, qp.qualidade
        FROM trials t
        LEFT JOIN subjects s ON s.experiment_id = t.experiment_id
        LEFT JOIN qualidade_pose qp ON qp.trial_id = t.id
        WHERE TRUE
    """
    params: list = []
    if experiment_id is not None:
        query += " AND t.experiment_id = %s"
        params.append(experiment_id)
    if phase is not None:
        query += " AND t.phase = %s"
        params.append(phase)
    if trial_ids:
        query += " AND t.id = ANY(%s)"
        params.append(list(trial_ids))
    query += " ORDER BY s.id NULLS LAST, t.day_number, t.trial_number_in_day, t.id"
    with conn.cursor() as cur:
        cur.execute(query, params)
        rows = [SimilarityTrial(*row) for row in cur.fetchall()]
    if trial_ids:
        missing = sorted(set(trial_ids) - {row.trial_id for row in rows})
        if missing:
            raise ValueError(
                "Trial(s) inexistente(s) ou fora do experimento/fase pedidos: "
                + ", ".join(f"#{i}" for i in missing)
                + "."
            )
    return rows


def latest_entry_execution_id(conn: psycopg.Connection, trial_id: int) -> int | None:
    """Id da execução `events enter` concluída mais recente do trial, ou `None`."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT max(id) FROM execucao
            WHERE trial_id = %s AND kind = 'processamento' AND status = 'concluido'
              AND parametros ->> 'comando' = %s
            """,
            (trial_id, ENTRY_COMMAND),
        )
        return cur.fetchone()[0]


def target_entry_time(
    conn: psycopg.Connection, *, trial_id: int, execucao_id: int, target_hole_number: int
) -> float | None:
    """Primeira entrada (E) no buraco-alvo numa execução de eventos, em s desde S.

    Args:
        target_hole_number: Índice do buraco que ocupa a posição do alvo neste trial
            (`target_hole_for_trial`, com a rotação).

    Returns:
        O tempo, ou `None` se a execução não registrou entrada no alvo (não entrou).
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT min(eb.t_s) FROM evento_buraco eb
            JOIN holes h ON h.id = eb.hole_id
            WHERE eb.trial_id = %s AND eb.execucao_id = %s AND eb.tipo = 'entrada'
              AND h.hole_number = %s
            """,
            (trial_id, execucao_id, target_hole_number),
        )
        value = cur.fetchone()[0]
    return None if value is None else float(value)
