"""Guarda central treino × probe (US-26 RN05, SCRUM-297)."""

from __future__ import annotations

import pytest

from barnes.metrics.phase import (
    PHASES,
    TrainingMetricOnProbeError,
    is_probe_trial,
    is_training_trial,
    require_training_trial,
)


def test_phases_match_the_database_check():
    assert PHASES == ("habituation", "acquisition", "probe")


@pytest.mark.parametrize(
    ("phase", "training", "probe"),
    [("acquisition", True, False), ("habituation", True, False), ("probe", False, True)],
)
def test_training_and_probe_are_exclusive(phase, training, probe):
    assert is_training_trial(phase) is training
    assert is_probe_trial(phase) is probe


@pytest.mark.parametrize("phase", [None, "", "Probe", "treino"])
def test_unknown_phase_is_refused_not_guessed(phase):
    with pytest.raises(ValueError, match="desconhecida"):
        is_training_trial(phase)
    with pytest.raises(ValueError, match="desconhecida"):
        is_probe_trial(phase)


def test_require_training_trial_refuses_probe():
    require_training_trial("acquisition", trial_id=1, metrica="x")
    with pytest.raises(TrainingMetricOnProbeError, match="#7 é um probe"):
        require_training_trial("probe", trial_id=7, metrica="a estratégia de busca (US-20)")
