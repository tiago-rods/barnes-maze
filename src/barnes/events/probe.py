"""Análise do probe trial: palpite, acerto e tempo na região do alvo (US-26).

Puro, sem banco e sem vídeo. Tudo no **referencial da sala** (US-05, RN03 do card):

- **Alvo histórico** (RN06): posição na sala do alvo do **último trial de treino**
  (`acquisition`) do animal, lida por `barnes.db.probe.historical_target`. Nunca o
  alvo marcado na montagem do probe nem um valor fixo.
- **primary_guess** (RN02, SCRUM-293): o primeiro buraco **checado**, isto é, o 1º
  item da sequência de visitação da US-15, com checagem = entrada E (US-13), não a
  descoberta D. Ver a diferença em relação ao `probes.csv` em
  `docs/decisoes-sem-laboratorio.md` §19.
- **correct_guess** (RN03, SCRUM-295): o buraco do palpite é o buraco que, no probe,
  ocupa a posição do alvo histórico na sala. É a mesma regra do projeto para casar
  ângulo e buraco (`geometry.reference_frame.room_angle_to_hole`: o buraco de menor
  distância angular, ou seja, dentro de meia separação entre buracos).
- **Região-alvo** (RN04, SCRUM-296): setor da plataforma centrado no alvo histórico,
  com a largura de `probe.regiao_alvo_largura_graus` (90° = o quadrante-alvo). Uma
  posição está na região se a distância angular circular, no referencial da sala, até
  o alvo for ≤ metade da largura (fronteira inclusiva). Tempo na região pelo
  `centro_corpo`; checagens na região pelos itens da sequência (entradas E).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from enum import StrEnum
from math import isfinite
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from barnes.events.sequence import SequenceItem
from barnes.geometry.reference_frame import circular_distance_deg

DEFAULT_CONFIG_PATH = Path("configs/default.yaml")


class ProbeConfigError(ValueError):
    """Seção `probe` ausente ou inválida em `configs/default.yaml` (US-26 RN04)."""


class ProbeAnalysisError(ValueError):
    """A análise do probe não tem base: trial não é probe, sem treino anterior etc."""


class RegionType(StrEnum):
    """Forma da região-alvo. Valor = texto aceito no YAML."""

    QUADRANTE = "quadrante"  # setor angular centrado no alvo (90° = quadrante)


@dataclass(frozen=True)
class ProbeParams:
    """Parâmetros da região-alvo (seção `probe` de `configs/default.yaml`).

    Attributes:
        regiao_alvo_tipo: Forma da região (setor centrado no alvo histórico).
        regiao_alvo_largura_graus: Largura do setor, em graus, em (0, 360].
    """

    regiao_alvo_tipo: RegionType
    regiao_alvo_largura_graus: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "regiao_alvo_tipo", RegionType(self.regiao_alvo_tipo))
        width = self.regiao_alvo_largura_graus
        if isinstance(width, bool) or not isinstance(width, int | float) or not isfinite(width):
            raise ValueError("'regiao_alvo_largura_graus' deve ser um número de graus.")
        if not 0 < width <= 360:
            raise ValueError("'regiao_alvo_largura_graus' deve estar em (0, 360].")
        object.__setattr__(self, "regiao_alvo_largura_graus", float(width))

    def as_record(self) -> dict[str, Any]:
        return {
            "regiao_alvo_tipo": self.regiao_alvo_tipo.value,
            "regiao_alvo_largura_graus": self.regiao_alvo_largura_graus,
        }


def load_probe_params(path: str | Path = DEFAULT_CONFIG_PATH) -> ProbeParams:
    """Lê a seção `probe` do YAML.

    Raises:
        ProbeConfigError: Arquivo ou seção ausente, chave vazia (`null`) ou inválida.
    """
    path = Path(path)
    if not path.is_file():
        raise ProbeConfigError(f"Arquivo de configuração não encontrado: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    section = data.get("probe") if isinstance(data, Mapping) else None
    if not isinstance(section, Mapping):
        raise ProbeConfigError(f"Seção 'probe' ausente em {path}.")
    for key in ("regiao_alvo_tipo", "regiao_alvo_largura_graus"):
        if section.get(key) is None:
            raise ProbeConfigError(
                f"'probe.{key}' está vazio em {path}: a região-alvo do probe (US-26 RN04, "
                "pergunta B7) precisa de tipo e largura."
            )
    tipos = ", ".join(t.value for t in RegionType)
    if section["regiao_alvo_tipo"] not in {t.value for t in RegionType}:
        raise ProbeConfigError(
            f"'probe.regiao_alvo_tipo' = {section['regiao_alvo_tipo']!r} desconhecido; use: {tipos}."
        )
    try:
        return ProbeParams(
            regiao_alvo_tipo=section["regiao_alvo_tipo"],
            regiao_alvo_largura_graus=section["regiao_alvo_largura_graus"],
        )
    except ValueError as exc:
        raise ProbeConfigError(f"probe: {exc}") from exc


@dataclass(frozen=True)
class HistoricalTarget:
    """Alvo do último trial de treino do animal, no referencial da sala (RN06).

    Attributes:
        treino_trial_id: O trial `acquisition` de onde o alvo foi lido.
        treino_maze_config_id: Montagem desse trial.
        treino_rotation_deg: Rotação da plataforma nesse trial.
        treino_buraco_platform: Buraco (índice da montagem de treino) que ocupava o alvo.
        angulo_deg_room: Posição do alvo na sala, em graus [0, 360).
    """

    treino_trial_id: int
    treino_maze_config_id: int
    treino_rotation_deg: float
    treino_buraco_platform: int
    angulo_deg_room: float


def angle_in_region(
    angles_deg_room: np.ndarray, target_deg_room: float, width_deg: float
) -> np.ndarray:
    """Máscara das posições angulares dentro do setor centrado no alvo (inclusivo)."""
    distance = circular_distance_deg(np.asarray(angles_deg_room, dtype=float), target_deg_room)
    return distance <= width_deg / 2.0 + 1e-9


@dataclass(frozen=True)
class RegionTime:
    """Tempo do `centro_corpo` na região-alvo e no resto da plataforma (RN01, Cenário 4).

    Attributes:
        tempo_regiao_s: Tempo com o centro do corpo dentro da região.
        tempo_fora_s: Tempo com o centro do corpo fora dela.
        tempo_sem_pose_s: Tempo sem o centro do corpo (não atribuído a nenhuma região).
        tempo_total_s: Duração da série (soma das três parcelas).
        fracao_regiao: `tempo_regiao_s / (tempo_regiao_s + tempo_fora_s)`; `None` sem
            nenhum tempo com pose. Com 90°, o acaso é 0,25.
        fracao_acaso: Fração da plataforma coberta pela região (largura / 360).
        quadrantes_s: Com 90°, tempo em cada quadrante: `alvo`, `horario` (+90°),
            `oposto` (+180°) e `anti_horario` (+270°), no sentido dos ângulos da sala.
            `None` para outras larguras.
    """

    tempo_regiao_s: float
    tempo_fora_s: float
    tempo_sem_pose_s: float
    tempo_total_s: float
    fracao_regiao: float | None
    fracao_acaso: float
    quadrantes_s: dict[str, float] | None


def _durations(t_s: np.ndarray) -> np.ndarray:
    """Duração atribuída a cada amostra: até a próxima; a última recebe o passo mediano."""
    if t_s.size == 0:
        return t_s.astype(float)
    if t_s.size == 1:
        return np.zeros(1)
    steps = np.diff(t_s)
    return np.append(steps, np.median(steps))


def time_in_region(
    t_s: np.ndarray,
    x_cm_room: np.ndarray,
    y_cm_room: np.ndarray,
    *,
    target_deg_room: float,
    width_deg: float,
) -> RegionTime:
    """Tempo na região-alvo, a partir das posições já no referencial da sala.

    Args:
        t_s: Tempos da série, crescentes.
        x_cm_room: Centro do corpo, x na sala (NaN = sem pose).
        y_cm_room: Centro do corpo, y na sala (NaN = sem pose).
        target_deg_room: Ângulo do alvo histórico na sala.
        width_deg: Largura do setor.

    Amostras sem pose não entram em nenhuma região (nunca são preenchidas), e uma
    amostra exatamente no centro da plataforma (ângulo indefinido) conta como fora.
    """
    t_s = np.asarray(t_s, dtype=float)
    x = np.asarray(x_cm_room, dtype=float)
    y = np.asarray(y_cm_room, dtype=float)
    durations = _durations(t_s)
    valid = np.isfinite(x) & np.isfinite(y)
    angles = np.degrees(np.arctan2(y, x)) % 360.0
    radius = np.hypot(x, y)
    inside = valid & (radius > 0) & angle_in_region(angles, target_deg_room, width_deg)
    tempo_regiao = float(durations[inside].sum())
    tempo_fora = float(durations[valid & ~inside].sum())
    observed = tempo_regiao + tempo_fora
    quadrantes = None
    if abs(width_deg - 90.0) < 1e-9:
        # Quadrante k cobre [alvo + 90k − 45°, alvo + 90k + 45°): cada amostra cai num só.
        # Só uma amostra exatamente sobre a fronteira de +45° pode diferir da região
        # (inclusiva dos dois lados), o que tem medida zero numa trajetória real.
        placed = valid & (radius > 0)
        offset = np.where(placed, angles - target_deg_room + 45.0, 0.0) % 360.0
        index = np.floor(offset / 90.0).astype(int) % 4
        quadrantes = {
            name: float(durations[placed & (index == k)].sum())
            for k, name in enumerate(("alvo", "horario", "oposto", "anti_horario"))
        }
    return RegionTime(
        tempo_regiao_s=tempo_regiao,
        tempo_fora_s=tempo_fora,
        tempo_sem_pose_s=float(durations[~valid].sum()),
        tempo_total_s=float(durations.sum()),
        fracao_regiao=None if observed == 0 else tempo_regiao / observed,
        fracao_acaso=width_deg / 360.0,
        quadrantes_s=quadrantes,
    )


@dataclass(frozen=True)
class ProbeGuess:
    """Palpite do probe (RN02, RN03).

    Attributes:
        primary_guess_buraco_platform: Buraco do 1º item da sequência (índice da
            montagem do probe); `None` se o animal não checou nenhum buraco.
        primary_guess_angulo_deg_room: Posição desse buraco na sala.
        primary_guess_t_s: Início dessa checagem (s desde S).
        correct_guess: O palpite é o buraco do alvo histórico; `None` sem palpite (não
            checou nada: não é acerto nem erro).
        alvo_buraco_platform: Buraco do probe que ocupa a posição do alvo histórico.
        distancia_angular_deg: Distância angular entre o palpite e o alvo, na sala.
    """

    primary_guess_buraco_platform: int | None
    primary_guess_angulo_deg_room: float | None
    primary_guess_t_s: float | None
    correct_guess: bool | None
    alvo_buraco_platform: int
    distancia_angular_deg: float | None


def primary_guess(
    sequence: Sequence[SequenceItem], *, target_hole_platform: int, target_deg_room: float
) -> ProbeGuess:
    """Primeiro buraco checado e se ele é o alvo histórico (SCRUM-293, SCRUM-295).

    Args:
        sequence: Sequência de visitação do probe (US-15, `build_sequence`), em ordem.
        target_hole_platform: Buraco do probe que ocupa a posição do alvo histórico
            (`room_angle_to_hole` com a montagem e a rotação do probe).
        target_deg_room: Ângulo do alvo histórico na sala.
    """
    if not sequence:
        return ProbeGuess(None, None, None, None, target_hole_platform, None)
    first = sequence[0]
    return ProbeGuess(
        primary_guess_buraco_platform=first.buraco_platform,
        primary_guess_angulo_deg_room=first.angulo_deg_room,
        primary_guess_t_s=first.inicio_s,
        correct_guess=first.buraco_platform == target_hole_platform,
        alvo_buraco_platform=target_hole_platform,
        distancia_angular_deg=float(circular_distance_deg(first.angulo_deg_room, target_deg_room)),
    )


@dataclass(frozen=True)
class ProbeResult:
    """Resultado da análise de um probe trial (Cenários 1, 2 e 4)."""

    alvo: HistoricalTarget
    palpite: ProbeGuess
    regiao: RegionTime
    checagens_regiao: int
    checagens_alvo: int
    checagens_total: int
    params: ProbeParams
    avisos: tuple[str, ...]

    def as_record(self) -> dict[str, Any]:
        return {
            "alvo_historico": asdict(self.alvo),
            "palpite": asdict(self.palpite),
            "regiao": asdict(self.regiao),
            "checagens_regiao": self.checagens_regiao,
            "checagens_alvo": self.checagens_alvo,
            "checagens_total": self.checagens_total,
            "parametros": self.params.as_record(),
            "avisos": list(self.avisos),
        }


def analyze_probe(
    *,
    sequence: Sequence[SequenceItem],
    t_s: np.ndarray,
    x_cm_room: np.ndarray,
    y_cm_room: np.ndarray,
    target: HistoricalTarget,
    target_hole_platform: int,
    params: ProbeParams,
) -> ProbeResult:
    """Palpite, acerto, tempo e checagens na região-alvo de um probe trial.

    Args:
        sequence: Sequência de visitação do probe (checagem = entrada E).
        t_s: Tempos da trajetória do probe.
        x_cm_room: Centro do corpo no referencial da sala (`positions_to_room`).
        y_cm_room: Idem, y.
        target: Alvo histórico (`historical_target`).
        target_hole_platform: Buraco do probe que ocupa a posição do alvo histórico.
        params: Região-alvo (`load_probe_params`).
    """
    width = params.regiao_alvo_largura_graus
    guess = primary_guess(
        sequence, target_hole_platform=target_hole_platform, target_deg_room=target.angulo_deg_room
    )
    region = time_in_region(
        t_s, x_cm_room, y_cm_room, target_deg_room=target.angulo_deg_room, width_deg=width
    )
    angles = np.array([item.angulo_deg_room for item in sequence], dtype=float)
    in_region = angle_in_region(angles, target.angulo_deg_room, width) if len(sequence) else angles
    avisos: list[str] = []
    if guess.correct_guess is None:
        avisos.append(
            "Nenhum buraco checado no probe: sem primary_guess, e correct_guess fica vazio "
            "(não é acerto nem erro)."
        )
    if region.fracao_regiao is None:
        avisos.append("Sem pose válida do centro do corpo: tempo na região não calculado.")
    elif region.tempo_sem_pose_s > 0:
        avisos.append(
            f"{region.tempo_sem_pose_s:.2f} s sem pose do centro do corpo, fora de qualquer "
            "região (não preenchido)."
        )
    return ProbeResult(
        alvo=target,
        palpite=guess,
        regiao=region,
        checagens_regiao=int(np.count_nonzero(in_region)),
        checagens_alvo=sum(1 for item in sequence if item.buraco_platform == target_hole_platform),
        checagens_total=len(sequence),
        params=params,
        avisos=tuple(avisos),
    )
