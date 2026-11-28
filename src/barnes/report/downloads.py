"""Quais arquivos de relatório podem ser baixados pelo assistente web.

`GET /api/report/download?path=` serve arquivos já gravados pelas exportações. Sem
restrição, ele serviria qualquer arquivo legível pelo servidor (o `.env`, com a senha do
banco, voltava com 200). Só valem arquivos **dentro** de `data/processed` e
`data/reports` (relativos à pasta em que o servidor roda), depois de resolver links e
`..`. Fora disso: `PermissionError`.
"""

from __future__ import annotations

import mimetypes
from collections.abc import Iterable
from pathlib import Path

DOWNLOAD_DIRS = (Path("data/processed"), Path("data/reports"))

MEDIA_TYPES = {
    ".csv": "text/csv",
    ".md": "text/markdown; charset=utf-8",
    ".json": "application/json",
    ".png": "image/png",
    ".pdf": "application/pdf",
    ".svg": "image/svg+xml",
}


class DownloadForbidden(PermissionError):
    """O caminho pedido fica fora das pastas de relatório."""


def resolve_download(path: str | Path, roots: Iterable[Path] = DOWNLOAD_DIRS) -> Path:
    """Caminho absoluto do arquivo pedido, se ele estiver dentro de uma pasta permitida.

    Args:
        path: Caminho recebido (relativo à pasta do servidor, ou absoluto).
        roots: Pastas permitidas; relativas à pasta atual do processo.

    Raises:
        DownloadForbidden: Fora das pastas permitidas (inclusive com `..` ou link).
        FileNotFoundError: Dentro delas, mas o arquivo não existe.
    """
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate
    candidate = candidate.resolve()
    allowed = [(Path.cwd() / root).resolve() for root in roots]
    if not any(candidate.is_relative_to(root) for root in allowed):
        raise DownloadForbidden("Só é possível baixar arquivos de data/processed ou data/reports.")
    if not candidate.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")
    return candidate


def media_type(path: Path) -> str:
    """Tipo do arquivo pela extensão; desconhecido vira `application/octet-stream`."""
    suffix = path.suffix.lower()
    if suffix in MEDIA_TYPES:
        return MEDIA_TYPES[suffix]
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "application/octet-stream"
