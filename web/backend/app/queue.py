"""Fila RQ (Redis), compartilhada pelos routers (enfileiram) e pelo worker (processa)."""

from __future__ import annotations

import redis
from rq import Queue

from .config import REDIS_URL

redis_conn = redis.Redis.from_url(REDIS_URL)
queue = Queue("default", connection=redis_conn)

# TTL curto do registro do worker: parado, ele renova o heartbeat a cada ~5 s, e um
# worker morto (janela fechada, processo encerrado) some da contagem em segundos, não
# nos ~7 min do padrão do RQ. `GET /api/health` só conta heartbeats recentes.
WORKER_TTL_S = 20
WORKER_ALIVE_S = 3 * WORKER_TTL_S
