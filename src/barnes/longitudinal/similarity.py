"""Similaridade entre trajetórias de trials diferentes, por DTW (US-24).

Puro, sem banco e sem vídeo. Recebe trajetórias **já no referencial da sala**
(`barnes.geometry.reference_frame.positions_to_room`, US-24 RN04) e devolve a matriz de
distâncias entre todos os pares (RN03). O cálculo é **sob demanda** (RN05): nada no
pipeline por trial (CLI de métricas, jobs web) importa este módulo. Só o comando
`barnes longitudinal similarity` o chama.

Passos (justificativa em `docs/definicoes-metricas.md`, "Similaridade de trajetórias"):

1. **Janela** (`resolve_window`): da soltura (S, t = 0) até a entrada no alvo (E),
   decisão da equipe (`docs/decisoes-sem-laboratorio.md`). Trial censurado (sem E até
   o tempo limite) vai até o tempo limite e fica marcado. Entrada não avaliada
   (detector não executado) não define janela: o trial é excluído, nunca tratado como
   censurado.
2. **Reamostragem** (`resample_by_arc_length`, RN02): N pontos igualmente espaçados
   ao longo do **caminho percorrido**, só com amostras válidas. Lacunas de pose ficam
   ligadas em linha reta entre a última amostra antes e a primeira depois delas, como
   na distância percorrida da US-16 (`metrics.latency.travelled_distance_cm`). Nunca se
   repete a posição anterior (sem ffill). Trajetórias com números de pontos diferentes
   saem com o mesmo N.
3. **DTW 2D** (`similarity_matrix`): `dtaidistance.dtw_ndim`, com custo euclidiano por
   ponto e resultado em cm. A biblioteca está no extra `longitudinal` (Apache-2.0) e é
   importada só na hora do cálculo, com mensagem clara se faltar. A banda de
   Sakoe–Chiba (`banda_sakoe_chiba`, em pontos da série reamostrada) é opcional;
   `null` = sem banda.

A distância de Fréchet discreta (`similaritymeasures`, MIT, no mesmo extra) fica só
como alternativa documentada: em Python ela custa O(n²) por par, sem implementação em
C, e a matriz de um experimento inteiro ficaria lenta.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from pathlib import Path

import numpy as np
import yaml

from barnes.metrics.latency import TargetEvent

DEFAULT_CONFIG_PATH = Path("configs/default.yaml")

EXTRA_HINT = (
    "Instale o extra junto com todos os extras que a máquina já usa, por exemplo "
    "`uv sync --extra anotacao --extra web --extra longitudinal` (um `uv sync` sem "
    "eles desinstala os demais)."
)


class SimilarityConfigError(ValueError):
    """Seção `longitudinal` ausente ou inválida em `configs/default.yaml` (US-24 RN01)."""


class MissingLongitudinalExtraError(RuntimeError):
    """`dtaidistance` não instalado: falta o extra `longitudinal` nesta máquina."""

    def __init__(self) -> None:
        super().__init__(
            "A similaridade por DTW (US-24) precisa do pacote dtaidistance, do extra "
            f"'longitudinal', que não está instalado. {EXTRA_HINT}"
        )


class SimilarityMethod(StrEnum):
    """Métrica de similaridade (RN01). Valor = texto aceito no YAML."""

    DTW = "dtw"


class Window(StrEnum):
    """Trecho da trajetória comparado. Valor = texto aceito no YAML."""

    ATE_ENTRADA_ALVO = "ate_entrada_alvo"
    TRIAL_INTEIRO = "trial_inteiro"


def _positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


@dataclass(frozen=True)
class SimilarityParams:
    """Parâmetros da similaridade (seção `longitudinal` de `configs/default.yaml`).

    São parâmetros do método escolhidos pela equipe, não limiares do G3.

    Attributes:
        metodo: Métrica (só `dtw` implementada).
        reamostragem_pontos: N, pontos de cada trajetória depois da reamostragem.
        janela: Trecho comparado.
        banda_sakoe_chiba: Deslocamento máximo entre índices no alinhamento do DTW,
            em pontos da série reamostrada; `None` = sem banda.
    """

    metodo: SimilarityMethod
    reamostragem_pontos: int
    janela: Window
    banda_sakoe_chiba: int | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "metodo", SimilarityMethod(self.metodo))
        object.__setattr__(self, "janela", Window(self.janela))
        if not _positive_int(self.reamostragem_pontos) or self.reamostragem_pontos < 2:
            raise ValueError("'reamostragem_pontos' deve ser um inteiro >= 2.")
        if self.banda_sakoe_chiba is not None and not _positive_int(self.banda_sakoe_chiba):
            raise ValueError("'banda_sakoe_chiba' deve ser um inteiro positivo, ou null.")

    def as_record(self) -> dict:
        return {
            "metodo": self.metodo.value,
            "reamostragem_pontos": self.reamostragem_pontos,
            "janela": self.janela.value,
            "banda_sakoe_chiba": self.banda_sakoe_chiba,
        }


def load_similarity_params(path: str | Path = DEFAULT_CONFIG_PATH) -> SimilarityParams:
    """Lê a seção `longitudinal` do YAML (RN01, RN02).

    Raises:
        SimilarityConfigError: Arquivo ou seção ausente, chave obrigatória vazia,
            método ou janela desconhecidos, ou valores fora da faixa.
    """
    path = Path(path)
    if not path.is_file():
        raise SimilarityConfigError(f"Arquivo de configuração não encontrado: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    section = data.get("longitudinal") if isinstance(data, Mapping) else None
    if not isinstance(section, Mapping):
        raise SimilarityConfigError(f"Seção 'longitudinal' ausente em {path}.")
    for key in ("metodo", "reamostragem_pontos", "janela"):
        if section.get(key) is None:
            raise SimilarityConfigError(f"'longitudinal.{key}' está vazio em {path}.")
    metodos = ", ".join(m.value for m in SimilarityMethod)
    if section["metodo"] not in {m.value for m in SimilarityMethod}:
        raise SimilarityConfigError(
            f"'longitudinal.metodo' = {section['metodo']!r} não implementado; use: {metodos}. "
            "Fréchet fica só como alternativa documentada (docs/definicoes-metricas.md)."
        )
    janelas = ", ".join(w.value for w in Window)
    if section["janela"] not in {w.value for w in Window}:
        raise SimilarityConfigError(
            f"'longitudinal.janela' = {section['janela']!r} desconhecida; use: {janelas}."
        )
    try:
        return SimilarityParams(
            metodo=section["metodo"],
            reamostragem_pontos=section["reamostragem_pontos"],
            janela=section["janela"],
            banda_sakoe_chiba=section.get("banda_sakoe_chiba"),
        )
    except ValueError as exc:
        raise SimilarityConfigError(f"longitudinal: {exc}") from exc


@dataclass(frozen=True)
class TrialWindow:
    """Trecho comparado de um trial.

    Attributes:
        fim_s: Fim da janela, em segundos desde S.
        censurado: Sem entrada no alvo até o tempo limite: a janela vai até o limite.
        motivo: `entrada_alvo`, `censurado_tempo_limite` ou `trial_inteiro`.
    """

    fim_s: float
    censurado: bool
    motivo: str


def resolve_window(
    janela: Window, entry: TargetEvent, *, tempo_limite_s: float
) -> TrialWindow | None:
    """Fim da janela de comparação de um trial.

    Args:
        janela: Janela configurada.
        entry: Entrada no alvo (E, US-13), com os três estados da US-16.
        tempo_limite_s: Tempo limite do trial (`trial.tempo_limite_s`, B5).

    Returns:
        A janela, ou `None` quando ela não é definida: com `ate_entrada_alvo` e o
        detector de entrada não executado (não se sabe onde a janela termina, e isso
        não é censura).
    """
    if (
        isinstance(tempo_limite_s, bool)
        or not isinstance(tempo_limite_s, int | float)
        or not isfinite(tempo_limite_s)
        or tempo_limite_s <= 0
    ):
        raise ValueError("O tempo limite do trial deve ser um número positivo, em segundos.")
    janela = Window(janela)
    if janela is Window.TRIAL_INTEIRO:
        return TrialWindow(fim_s=float(tempo_limite_s), censurado=False, motivo="trial_inteiro")
    if not entry.avaliado:
        return None
    if entry.t_s is not None and entry.t_s <= tempo_limite_s:
        return TrialWindow(fim_s=float(entry.t_s), censurado=False, motivo="entrada_alvo")
    return TrialWindow(fim_s=float(tempo_limite_s), censurado=True, motivo="censurado_tempo_limite")


def _valid_rows(points: np.ndarray) -> np.ndarray:
    points = np.asarray(points, dtype=float)
    if points.ndim != 2 or points.shape[1] != 2:
        raise ValueError("A trajetória deve ser uma matriz (amostras × 2) de posições x, y.")
    return points[np.isfinite(points).all(axis=1)]


def path_length_cm(points: np.ndarray) -> float:
    """Comprimento do caminho pelas amostras válidas (linhas com NaN ficam de fora)."""
    valid = _valid_rows(points)
    if len(valid) < 2:
        return 0.0
    return float(np.hypot(*np.diff(valid, axis=0).T).sum())


def resample_by_arc_length(points: np.ndarray, n: int) -> np.ndarray:
    """N pontos igualmente espaçados ao longo do caminho percorrido (RN02, Cenário 2).

    Args:
        points: Posições (amostras × 2), em ordem de tempo. Linhas com NaN (pose
            ausente) são descartadas, não preenchidas, e as amostras válidas vizinhas
            ficam ligadas em linha reta.
        n: Número de pontos da saída (>= 2).

    Returns:
        Matriz (n × 2). O primeiro e o último ponto são a primeira e a última amostras
        válidas. Se o animal não se moveu (comprimento zero), os n pontos são a mesma
        posição.

    Raises:
        ValueError: N inválido ou nenhuma amostra válida.
    """
    if not _positive_int(n) or n < 2:
        raise ValueError("O número de pontos da reamostragem deve ser um inteiro >= 2.")
    valid = _valid_rows(points)
    if len(valid) == 0:
        raise ValueError("Trajetória sem nenhuma amostra válida: não há o que reamostrar.")
    if len(valid) == 1:
        return np.repeat(valid, n, axis=0)
    cumulative = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(valid, axis=0).T))])
    total = cumulative[-1]
    if total == 0:
        return np.repeat(valid[:1], n, axis=0)
    targets = np.linspace(0.0, total, n)
    return np.column_stack(
        [np.interp(targets, cumulative, valid[:, 0]), np.interp(targets, cumulative, valid[:, 1])]
    )


def _dtw_module():
    """Importa o DTW só na hora do cálculo (extra opcional, RN05)."""
    try:
        from dtaidistance import dtw, dtw_ndim
    except ImportError as exc:
        raise MissingLongitudinalExtraError() from exc
    # Extensão em C compilada no wheel: ~1000× mais rápida que o Python puro.
    return dtw_ndim, getattr(dtw, "dtw_cc", None) is not None


@dataclass(frozen=True)
class SimilarityMatrix:
    """Matriz de distâncias entre trajetórias (RN03).

    Attributes:
        distancias: Matriz (k × k), simétrica, diagonal 0, em cm.
        params: Parâmetros usados.
        backend: `c` (extensão compilada do dtaidistance) ou `python`.
        reamostradas: As séries comparadas (k × n × 2), no referencial da sala.
    """

    distancias: np.ndarray
    params: SimilarityParams
    backend: str
    reamostradas: np.ndarray


def similarity_matrix(
    trajectories: Sequence[np.ndarray], params: SimilarityParams
) -> SimilarityMatrix:
    """Distância DTW entre todos os pares de trajetórias (RN01-RN03, Cenário 1).

    Args:
        trajectories: Uma matriz (amostras × 2) por trial, já no referencial da sala e
            já cortada na janela. Pode ter NaN (pose ausente) e tamanhos diferentes.
        params: Parâmetros (`load_similarity_params`).

    Returns:
        A matriz, simétrica e com diagonal 0.

    Raises:
        ValueError: Menos de duas trajetórias, ou alguma sem amostra válida.
        MissingLongitudinalExtraError: O extra `longitudinal` não está instalado.
    """
    if len(trajectories) < 2:
        raise ValueError("A matriz de similaridade precisa de ao menos duas trajetórias.")
    series = [resample_by_arc_length(points, params.reamostragem_pontos) for points in trajectories]
    dtw_ndim, use_c = _dtw_module()
    raw = dtw_ndim.distance_matrix(
        [np.ascontiguousarray(s, dtype=np.double) for s in series],
        window=params.banda_sakoe_chiba,
        use_c=use_c,
    )
    # Só o triângulo superior é garantido; o resto é espelhado (simetria exata, diagonal 0).
    upper = np.triu(np.asarray(raw, dtype=float), k=1)
    if not np.isfinite(upper[np.triu_indices(len(series), k=1)]).all():
        raise ValueError("A matriz DTW tem distâncias não finitas; confira as trajetórias.")
    distances = upper + upper.T
    return SimilarityMatrix(
        distancias=distances,
        params=params,
        backend="c" if use_c else "python",
        reamostradas=np.stack(series),
    )
