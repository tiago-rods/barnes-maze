"""Marca de fps variável dos trials comparados no relatório de concordância (US-29)."""

from __future__ import annotations

import psycopg

from barnes.pose.annotations import TRIAL_KEY_LENGTH, trial_key
from barnes.report.concordancia import TrialFps


def trials_fps(
    conn: psycopg.Connection, trial_ids: tuple[int, ...], trial_keys: tuple[str, ...]
) -> list[TrialFps]:
    """Trials pelos ids do banco ou pelas chaves de hash da US-08 (`trial_key`).

    Só leitura. Trial que não está no banco simplesmente não aparece.
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, filename, content_hash, fps_is_variable FROM trials
            WHERE id = ANY(%s) OR left(content_hash, %s) = ANY(%s)
            ORDER BY id
            """,
            (list(trial_ids), TRIAL_KEY_LENGTH, list(trial_keys)),
        )
        rows = cur.fetchall()
    return [
        TrialFps(
            trial_id=trial_id,
            filename=filename,
            trial_key=trial_key(content_hash),
            fps_is_variable=bool(variable),
        )
        for trial_id, filename, content_hash, variable in rows
    ]
