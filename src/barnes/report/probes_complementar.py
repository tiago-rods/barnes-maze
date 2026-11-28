"""`probes_complementar.csv`: a análise de palpite do probe (US-26), ao lado do `probes.csv`.

Nunca dentro do `probes.csv`: o `barnes_maze.py` do laboratório lê só as colunas da
US-25, e as medidas da US-26 vão em arquivo complementar
(`docs/decisoes-sem-laboratorio.md` §4 e §11). `animal`, `group` e `probe` repetem a
chave do `probes.csv`, para juntar os dois.

O `primary_*` do `probes.csv` é a **descoberta** D do alvo antigo; o `primary_guess`
daqui é a primeira **entrada** E (checagem) de qualquer buraco. São medidas
diferentes, ver §19 das decisões.
"""

from __future__ import annotations

from barnes.db.export import TrialIdentity
from barnes.db.probe import StoredProbeResult
from barnes.report import MISSING, with_missing_marker

PROBES_COMPLEMENTAR_COLUMNS = (
    "animal",
    "group",
    "probe",
    "trial_id",
    "execucao_id",
    "treino_trial_id",
    "target_angle_deg_room",
    "target_hole_platform",
    "primary_guess_hole_platform",
    "primary_guess_angle_deg_room",
    "primary_guess_t_s",
    "correct_guess",
    "target_region_type",
    "target_region_width_deg",
    "time_target_region_s",
    "time_observed_s",
    "target_region_fraction",
    "checks_target_region",
    "checks_total",
)


def build_probes_complementar_row(
    identity: TrialIdentity, result: StoredProbeResult, *, probe_number: int
) -> dict:
    """Uma linha por probe, com o resultado atual de `resultado_probe`."""
    row = {
        "animal": identity.animal,
        "group": identity.group_label,
        "probe": probe_number,
        "trial_id": result.trial_id,
        "execucao_id": result.execucao_id,
        "treino_trial_id": result.treino_trial_id,
        "target_angle_deg_room": result.alvo_angulo_deg_room,
        "target_hole_platform": result.alvo_buraco_platform,
        "primary_guess_hole_platform": result.primary_guess_buraco_platform,
        "primary_guess_angle_deg_room": result.primary_guess_angulo_deg_room,
        "primary_guess_t_s": result.primary_guess_t_s,
        "correct_guess": None if result.correct_guess is None else int(result.correct_guess),
        "target_region_type": result.regiao_tipo,
        "target_region_width_deg": result.regiao_largura_graus,
        "time_target_region_s": result.tempo_regiao_s,
        "time_observed_s": result.tempo_observado_s,
        "target_region_fraction": result.fracao_tempo_regiao,
        "checks_target_region": result.checagens_regiao,
        "checks_total": result.checagens_total,
    }
    return with_missing_marker(row)


def missing_probes_complementar_row(
    identity: TrialIdentity, *, trial_id: int, probe_number: int
) -> dict:
    """Probe sem análise (`barnes probe analyze` não rodou): tudo vazio, menos a chave."""
    row = {column: MISSING for column in PROBES_COMPLEMENTAR_COLUMNS}
    row.update(
        {
            "animal": identity.animal or MISSING,
            "group": identity.group_label or MISSING,
            "probe": probe_number,
            "trial_id": trial_id,
        }
    )
    return row
