"""`GET /api/health` — banco, fila e workers, para a faixa de aviso do assistente.

Nunca devolve usuário, senha nem a URL completa: só host e porta. A checagem do banco é
`barnes.db.connection.database_status` (inclui migrações pendentes); a da fila fica aqui
porque depende do RQ, que é do extra `web`. Responde 200 mesmo com algo fora do ar: o
corpo é que diz o quê.
"""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import urlsplit

import redis
from fastapi import APIRouter
from rq import Worker

from barnes.db.connection import database_status

from ..config import REDIS_URL
from ..queue import WORKER_ALIVE_S
from ..schemas.health import ComponentHealth, Health

router = APIRouter(prefix="/api/health", tags=["health"])

QUEUE_HINT = (
    "Fila fora do ar em {where}: inicie o Valkey (ex.: `podman start barnes-valkey` ou "
    "`docker compose up -d`) e reabra com scripts/iniciar.ps1."
)
NO_WORKER_HINT = (
    "Nenhum worker conectado: as etapas ficam em 'queued'. Rode scripts/iniciar.ps1 (ou "
    "`uv run --no-sync python -m web.backend.worker`)."
)


def _where(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.hostname or 'localhost'}:{parts.port or 6379}"


def _alive(worker: Worker, now: datetime) -> bool:
    beat = worker.last_heartbeat
    if beat is None:
        return False
    if beat.tzinfo is None:
        beat = beat.replace(tzinfo=UTC)
    return (now - beat).total_seconds() <= WORKER_ALIVE_S


def queue_status(url: str = REDIS_URL) -> tuple[ComponentHealth, int | None]:
    """Fila (ping) e workers vivos (heartbeat recente); `None` workers se a fila cair."""
    where = _where(url)
    client = redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=2)
    try:
        client.ping()
        now = datetime.now(UTC)
        workers = sum(1 for worker in Worker.all(connection=client) if _alive(worker, now))
    except redis.exceptions.RedisError:
        return ComponentHealth(ok=False, detail=QUEUE_HINT.format(where=where)), None
    finally:
        client.close()
    return ComponentHealth(ok=True, detail=f"Fila respondendo em {where}."), workers


@router.get("", response_model=Health)
def health() -> Health:
    db = database_status()
    queue, workers = queue_status()
    worker_health = ComponentHealth(
        ok=bool(workers),
        detail=(
            f"{workers} worker(s) conectado(s)."
            if workers
            else ("Sem fila, não há como contar os workers." if workers is None else NO_WORKER_HINT)
        ),
    )
    return Health(
        ok=db.ok and queue.ok and worker_health.ok,
        database=ComponentHealth(ok=db.ok, detail=db.detail),
        pending_migrations=list(db.pending_migrations),
        queue=queue,
        workers=workers or 0,
        workers_health=worker_health,
    )
