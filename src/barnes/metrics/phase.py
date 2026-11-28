"""Guarda central entre trial de treino e probe trial (US-26 RN05, SCRUM-297).

A marca é `trials.phase` (CHECK da 0001: `habituation`, `acquisition`, `probe`). No
probe trial não há buraco-alvo a alcançar (`docs/decisoes-sem-laboratorio.md` §11),
então as métricas de treino **ao alvo** não se aplicam e nunca são calculadas para
ele: latência S→D/S→E e seus eventos (US-16), erros (US-17), eficiência de rota (US-19
e US-02), estratégia e entropia até o alvo (US-20). Ficam `None`. O que vale para
qualquer fase continua: distância e velocidade do trial inteiro (US-18) e os eventos
por buraco (US-11/13), que são a entrada da análise do probe (`events.probe`).

Todo estágio que grava métricas de treino consulta `is_training_trial` antes de
calcular: o job web `trial_metrics`, o `metrics process` e a classificação de
estratégia. Não espalhe comparações com a string "probe" pelo código.
"""

from __future__ import annotations

PROBE_PHASE = "probe"
TRAINING_PHASES = ("habituation", "acquisition")
PHASES = (*TRAINING_PHASES, PROBE_PHASE)

TRAINING_METRICS_SKIPPED = (
    "Probe trial (US-26 RN05): métricas de treino ao alvo (latência e eventos S→D/S→E, "
    "erros, eficiência de rota, estratégia e entropia) não são calculadas; ficam vazias. "
    "Use `barnes probe analyze` para o palpite e o tempo na região-alvo."
)


def _check(phase: str) -> str:
    if phase not in PHASES:
        raise ValueError(
            f"Fase {phase!r} desconhecida; use uma de {', '.join(PHASES)} (trials.phase)."
        )
    return phase


def is_probe_trial(phase: str) -> bool:
    """True para `phase = 'probe'`.

    Raises:
        ValueError: Fase desconhecida (inclusive `None`): sem a marca, não se sabe se
            as métricas de treino se aplicam, e o cálculo não deve supor nenhum dos dois.
    """
    return _check(phase) == PROBE_PHASE


def is_training_trial(phase: str) -> bool:
    """True para as fases em que as métricas de treino ao alvo se aplicam.

    Raises:
        ValueError: Fase desconhecida (inclusive `None`).
    """
    return _check(phase) in TRAINING_PHASES


class TrainingMetricOnProbeError(ValueError):
    """Pedido de uma métrica de treino ao alvo para um probe trial (US-26 RN05)."""


def require_training_trial(phase: str, *, trial_id: int, metrica: str) -> None:
    """Recusa calcular uma métrica de treino ao alvo para um probe trial.

    Raises:
        TrainingMetricOnProbeError: O trial é um probe.
        ValueError: Fase desconhecida.
    """
    if not is_training_trial(phase):
        raise TrainingMetricOnProbeError(
            f"Trial #{trial_id} é um probe trial: {metrica} é métrica de treino ao alvo e "
            "não é calculada no probe (US-26 RN05). Use `barnes probe analyze`."
        )
