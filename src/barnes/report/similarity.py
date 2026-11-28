"""Saídas da similaridade de trajetórias (US-24): matriz CSV, manifesto JSON e heatmap.

Só escrita de arquivos. Nada vai para o banco: a matriz é um resultado sob demanda
(RN05), reproduzível pelo manifesto (método, N, janela, trials, sha256 de cada
trajetória, commit e `versao_definicoes`).
"""

from __future__ import annotations

import csv
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

MATRIX_FILE = "matriz.csv"
MANIFEST_FILE = "manifesto.json"
HEATMAP_FILE = "heatmap.png"


def write_matrix_csv(path: Path, trial_ids: Sequence[int], distances: np.ndarray) -> None:
    """Matriz quadrada, com os ids dos trials na primeira linha e na primeira coluna."""
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["trial_id", *trial_ids])
        for trial_id, row in zip(trial_ids, distances, strict=True):
            writer.writerow([trial_id, *(repr(float(v)) for v in row)])


def write_heatmap(path: Path, labels: Sequence[str], distances: np.ndarray, *, title: str) -> None:
    """Heatmap da matriz (cm), com os rótulos dos trials nos dois eixos."""
    size = max(4.0, min(16.0, 0.35 * len(labels) + 2.5))
    fig = Figure(figsize=(size + 1.2, size))
    FigureCanvasAgg(fig)
    ax = fig.add_subplot()
    image = ax.imshow(distances, cmap="viridis", interpolation="nearest")
    ax.set_xticks(range(len(labels)), labels, rotation=90, fontsize=7)
    ax.set_yticks(range(len(labels)), labels, fontsize=7)
    ax.set_title(title, fontsize=9)
    fig.colorbar(image, ax=ax, label="Distância DTW (cm)")
    fig.savefig(path, dpi=160, bbox_inches="tight")


def export_similarity(
    directory: Path,
    *,
    trial_ids: Sequence[int],
    labels: Sequence[str],
    distances: np.ndarray,
    manifest: dict[str, Any],
) -> Path:
    """Grava as três saídas num diretório novo e devolve o diretório.

    Raises:
        FileExistsError: O diretório já existe (cada rodada tem o seu).
    """
    directory.mkdir(parents=True, exist_ok=False)
    write_matrix_csv(directory / MATRIX_FILE, trial_ids, distances)
    params = manifest["parametros"]
    write_heatmap(
        directory / HEATMAP_FILE,
        labels,
        distances,
        title=(
            f"US-24 — {params['metodo'].upper()}, N = {params['reamostragem_pontos']}, "
            f"janela {params['janela']} (referencial da sala)"
        ),
    )
    manifest = {**manifest, "arquivos": [MATRIX_FILE, MANIFEST_FILE, HEATMAP_FILE]}
    with (directory / MANIFEST_FILE).open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, ensure_ascii=False, allow_nan=False)
    return directory
