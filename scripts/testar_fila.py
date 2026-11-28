"""Confere se um servidor de fila funciona com o RQ do assistente web (US-30).

Uso, na raiz do repositório:

    uv run --no-sync python scripts/testar_fila.py [redis://localhost:6380/15]

Enfileira jobs de teste (um que dá certo, um que falha e cinco em lote), roda um
`SimpleWorker` em modo burst (como `web/backend/worker.py`, sem fork) e confere status,
resultados e registros. Usa o banco lógico **15** por padrão e o **apaga**: não aponte
para um banco lógico com jobs de verdade.

Foi este teste que mostrou, em 28/11/2026, que o Valkey 8.1 funciona e que o Garnet não
(sem Redis Streams: `unknown command 'XADD'`). Ver `docs/decisoes-sem-laboratorio.md` §20.
"""

from __future__ import annotations

import sys
import time

import redis
from rq import Queue, SimpleWorker
from rq.job import JobStatus

DEFAULT_URL = "redis://localhost:6380/15"


def main(url: str) -> int:
    conn = redis.Redis.from_url(url)
    try:
        conn.ping()
    except redis.exceptions.ConnectionError:
        print(f"FALHOU: nenhum servidor de fila respondendo em {url}.")
        return 1
    server = conn.info("server")
    print(f"Servidor em {url}: {server.get('server_name', 'redis')} {server.get('redis_version')}")
    try:
        conn.execute_command("XADD", "barnes:teste-streams", "*", "campo", "1")
        conn.delete("barnes:teste-streams")
    except redis.exceptions.ResponseError as exc:
        print(f"FALHOU: o servidor não tem Redis Streams, que o RQ exige ({exc}).")
        return 1
    conn.flushdb()
    queue = Queue("teste-barnes", connection=conn)
    ok = queue.enqueue("math.hypot", 3, 4, job_timeout=30, result_ttl=600)
    bad = queue.enqueue("math.sqrt", "não é número", job_timeout=30)
    batch = [queue.enqueue("math.pow", 2, i) for i in range(5)]
    start = time.perf_counter()
    SimpleWorker([queue], connection=conn).work(burst=True, logging_level="WARNING")
    elapsed = time.perf_counter() - start
    ok.refresh()
    bad.refresh()
    checks = {
        "job com sucesso terminou com o resultado certo": (
            ok.get_status() == JobStatus.FINISHED and ok.return_value() == 5.0
        ),
        "job com erro ficou marcado como falho": bad.get_status() == JobStatus.FAILED,
        "jobs em lote terminaram na ordem": (
            [job.return_value() for job in batch] == [1.0, 2.0, 4.0, 8.0, 16.0]
        ),
    }
    conn.flushdb()
    for description, passed in checks.items():
        print(f"  {'OK' if passed else 'FALHOU'}: {description}")
    if all(checks.values()):
        print(f"Fila compatível com o RQ ({elapsed:.2f} s).")
        return 0
    print("Fila INCOMPATÍVEL com o RQ.")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_URL))
