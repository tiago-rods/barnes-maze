"""Serve o build estático do front (`web/frontend/dist`) pela própria FastAPI (US-30).

No laboratório não há Node: o front é construído uma vez no empacotamento
(`npm run build`, `scripts/empacotar.ps1`) e a FastAPI entrega os arquivos. Em
desenvolvimento continua valendo o Vite (`npm run dev`, porta 5173, com proxy para a
API).

Regras:

- `/api/...` é sempre da API. Uma rota de API inexistente devolve o 404 JSON da
  FastAPI, nunca o `index.html` (isso esconderia erros de URL no front).
- Arquivo que existe no `dist` (ex.: `/assets/index-xxx.js`, `/favicon.svg`) é
  entregue como arquivo.
- Qualquer outro caminho é uma rota do React Router (`/dashboard`,
  `/trials/12`): devolve o `index.html` (fallback de SPA).
- Nada fora do `dist` é servido, mesmo com `..` no caminho.
- Sem build, as rotas do front explicam como gerá-lo, e a API continua funcionando.

Registre com `mount_frontend(app)` **depois** de todos os routers da API.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

DEFAULT_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
API_PREFIX = "api"

MISSING_BUILD = (
    "O front do Barnes Maze ainda não foi construído nesta instalação.\n"
    "Na máquina de empacotamento, rode scripts\\empacotar.ps1 (ou, em web/frontend, "
    "npm ci e npm run build) e copie web/frontend/dist para cá.\n"
    "A API continua disponível em /api e a documentação em /docs."
)


def frontend_dist() -> Path:
    """Pasta do build: `BARNES_FRONTEND_DIST`, ou `web/frontend/dist` do repositório."""
    return Path(os.environ.get("BARNES_FRONTEND_DIST", DEFAULT_DIST)).resolve()


def _inside(base: Path, candidate: Path) -> bool:
    try:
        candidate.resolve().relative_to(base)
    except ValueError:
        return False
    return True


def mount_frontend(app: FastAPI, dist: Path | None = None) -> None:
    """Acrescenta os assets e o fallback de SPA ao app, sem tocar nas rotas da API.

    Args:
        app: O app da FastAPI, com os routers da API já incluídos.
        dist: Pasta do build; padrão `frontend_dist()`.
    """
    dist = (dist or frontend_dist()).resolve()
    index = dist / "index.html"
    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        first = full_path.split("/", 1)[0]
        if first == API_PREFIX:
            raise HTTPException(status_code=404, detail="Not Found")
        if not index.is_file():
            return PlainTextResponse(MISSING_BUILD, status_code=503)
        if full_path:
            candidate = dist / full_path
            if _inside(dist, candidate) and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(index)
