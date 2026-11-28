"""Relatório de concordância humano-máquina (US-29).

Consolida, sem fazer nenhuma comparação nova (RN01), as rodadas de validação que as
outras histórias **já gravaram em disco**. Cada leitor só lê o artefato da sua fonte:

| História | Artefato lido | Critério (constante importada) |
|---|---|---|
| US-08 | `data/pose/evaluations/*/avaliacao.json` | `pose.evaluation.MAX_BODY_FRACTION` |
| US-12 | `data/calibration/events/*.json` (`kind = descoberta`) | `events.calibration.TOLERANCES_SECONDS` |
| US-13 | `data/calibration/events/*.json` (`kind = entrada`) | idem |
| US-15 | `data/events/sequence-*/comparacao.json` | `events.sequence.SEQUENCE_AGREEMENT_THRESHOLD` |
| US-16, US-17 | — (não há ferramenta de comparação) | — |
| US-18 | `data/validation/distance/distance-*/correlacao.json` | `metrics.validation.R_THRESHOLD` |
| US-21 | `data/validation/strategy/agreement-*/rodada.json` | `strategy.agreement.KAPPA_THRESHOLD` |

De cada fonte vale a rodada **mais recente** (data de modificação do arquivo): uma
reprovação nova não fica escondida atrás de uma aprovação antiga.

Status de cada seção (RN02, RN04):

- `aprovado`: a rodada mais recente foi uma comparação real e passou no critério;
- `pendente`: houve comparação e ela reprovou (ou só existe rodada de calibração, no
  caso da US-21). Sai o valor obtido e a diferença para o critério;
- `bloqueado`: não há referência humana ou nenhuma rodada foi registrada. Fonte
  ausente, ilegível ou incoerente cai aqui, **nunca** em `aprovado`.

O resumo geral só é `aprovado` se todas as seções forem `aprovado` (SCRUM-306).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from math import isfinite
from pathlib import Path
from typing import Any

from barnes.events.calibration import TOLERANCES_SECONDS, CalibrationError, load_saved_round
from barnes.events.sequence import SEQUENCE_AGREEMENT_THRESHOLD
from barnes.metrics.validation import R_THRESHOLD
from barnes.pose.evaluation import MAX_BODY_FRACTION
from barnes.strategy.agreement import KAPPA_THRESHOLD

NO_ANNOTATION = (
    "não há anotação manual do laboratório nem fonte pública com pontuação humana "
    "(docs/decisoes-sem-laboratorio.md §5.1)"
)


class Status(StrEnum):
    APROVADO = "aprovado"
    PENDENTE = "pendente"
    BLOQUEADO = "bloqueado"


class Direction(StrEnum):
    """Como o valor se compara ao limiar do critério."""

    MINIMO = "minimo"  # passa com valor >= limiar
    MAXIMO = "maximo"  # passa com valor <= limiar
    MAXIMO_ESTRITO = "maximo_estrito"  # passa com valor < limiar


@dataclass(frozen=True)
class Section:
    """Uma validação no formato padrão do relatório (SCRUM-303).

    Attributes:
        historia: `US-08`, `US-12` etc.
        metrica: O que foi comparado.
        criterio: Texto do critério de aceite.
        limiar: Valor do critério (constante do código); `None` se não se aplica.
        sentido: Como o valor se compara ao limiar.
        valor: Valor obtido na rodada; `None` sem comparação.
        status: aprovado, pendente ou bloqueado.
        motivo: Por que este status, em uma frase.
        fonte: Arquivo da rodada usada, ou `None`.
        rodadas: Quantas rodadas desta fonte foram encontradas.
        trial_ids: Trials comparados (ids do banco), para a seção de fps variável.
        trial_keys: Trials comparados identificados pelo hash (US-08, `trial_key`).
        detalhes: Números complementares da rodada (contagens, viés, n).
    """

    historia: str
    metrica: str
    criterio: str
    limiar: float | None
    sentido: Direction | None
    valor: float | None
    status: Status
    motivo: str
    fonte: str | None = None
    rodadas: int = 0
    trial_ids: tuple[int, ...] = ()
    trial_keys: tuple[str, ...] = ()
    detalhes: dict[str, Any] = field(default_factory=dict)

    @property
    def diferenca(self) -> float | None:
        """`valor − limiar`; com `minimo`, negativo = falta; com `maximo`, positivo = excesso."""
        if self.valor is None or self.limiar is None:
            return None
        return self.valor - self.limiar

    def as_record(self) -> dict[str, Any]:
        record = asdict(self)
        record["status"] = self.status.value
        record["sentido"] = None if self.sentido is None else self.sentido.value
        record["diferenca"] = self.diferenca
        record["trial_ids"] = list(self.trial_ids)
        record["trial_keys"] = list(self.trial_keys)
        return record


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float) or not isfinite(value):
        return None
    return float(value)


def _latest(paths: Iterable[Path]) -> list[Path]:
    """Mais recente primeiro (mtime; o nome desempata)."""
    return sorted(paths, key=lambda path: (path.stat().st_mtime, path.as_posix()), reverse=True)


def _json(path: Path) -> Mapping[str, Any] | None:
    try:
        document = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return document if isinstance(document, Mapping) else None


def _blocked(base: dict[str, Any], motivo: str, **extra: Any) -> Section:
    return Section(**base, valor=None, status=Status.BLOQUEADO, motivo=motivo, **extra)


def _ids(rows: Any, key: str = "trial_id") -> tuple[int, ...]:
    if not isinstance(rows, list):
        return ()
    ids = {
        row.get(key)
        for row in rows
        if isinstance(row, Mapping)
        and isinstance(row.get(key), int)
        and not isinstance(row.get(key), bool)
    }
    return tuple(sorted(ids))


# --- US-08: erro de pose contra a anotação do conjunto de teste -------------------------


def read_pose_evaluation(root: Path) -> Section:
    """US-08: mediana do erro normalizado pelo corpo < 0,5, global e em cada região."""
    base = {
        "historia": "US-08",
        "metrica": "erro mediano da pose / comprimento do corpo, no teste congelado",
        "criterio": (
            f"< {MAX_BODY_FRACTION:g} corpo no global e em cada região (centro, borda, buraco), "
            "por ponto e agregado, sem predição ausente"
        ),
        "limiar": MAX_BODY_FRACTION,
        "sentido": Direction.MAXIMO_ESTRITO,
    }
    paths = _latest(Path(root).glob("*/avaliacao.json"))
    if not paths:
        return _blocked(
            base,
            f"nenhuma avaliação de `barnes pose evaluate` encontrada em `{Path(root).as_posix()}`",
        )
    path = paths[0]
    report = _json(path)
    accepted = None if report is None else report.get("accepted")
    regions = None if report is None else report.get("regions")
    if not isinstance(accepted, bool) or not isinstance(regions, Mapping):
        return _blocked(
            base,
            f"avaliação ilegível ou incompleta: {path.as_posix()}",
            fonte=path.as_posix(),
            rodadas=len(paths),
        )
    medians: list[float | None] = []
    for summary in [report.get("global"), *regions.values()]:
        aggregate = summary.get("aggregate") if isinstance(summary, Mapping) else None
        if not isinstance(aggregate, Mapping):
            medians.append(None)
            continue
        if aggregate.get("median_unbounded"):
            medians.append(None)
        else:
            medians.append(_number(aggregate.get("median_error_body_fraction")))
    worst = None if any(m is None for m in medians) else max(medians)
    keys = tuple(sorted(k for k in report.get("test_trials", []) if isinstance(k, str)))
    if accepted:
        return Section(
            **base,
            valor=worst,
            status=Status.APROVADO,
            motivo="avaliação aprovada no teste congelado",
            fonte=path.as_posix(),
            rodadas=len(paths),
            trial_keys=keys,
        )
    motivo = "avaliação reprovada"
    if worst is None:
        motivo += " (predições ausentes ou região sem amostras: erro infinito)"
    return Section(
        **base,
        valor=worst,
        status=Status.PENDENTE,
        motivo=motivo,
        fonte=path.as_posix(),
        rodadas=len(paths),
        trial_keys=keys,
    )


# --- US-12/US-13: tempos de descoberta e entrada contra D3 --------------------------------


def read_event_calibration(root: Path, kind: str) -> Section:
    """US-12 (descoberta, 0,5 s) ou US-13 (entrada, 0,3 s): todo par dentro da tolerância."""
    tolerance = TOLERANCES_SECONDS[kind]
    historia = "US-12" if kind == "descoberta" else "US-13"
    base = {
        "historia": historia,
        "metrica": f"erro absoluto do tempo de {kind} contra o observador (D3)",
        "criterio": (
            f"|erro| <= {tolerance:g} s em todas as ocorrências pareadas, sem ausentes "
            "nem eventos extras"
        ),
        "limiar": tolerance,
        "sentido": Direction.MAXIMO,
    }
    rounds: list[tuple[Path, Mapping[str, Any]]] = []
    invalid = 0
    for path in _latest(Path(root).glob("*.json")):
        try:
            report = load_saved_round(path)
        except CalibrationError:
            invalid += 1
            continue
        if report.get("kind") == kind:
            rounds.append((path, report))
    extra = {"rodadas": len(rounds)}
    if not rounds:
        motivo = f"nenhuma rodada de `barnes events calibrate --kind {kind}`; {NO_ANNOTATION}"
        if invalid:
            motivo += f" ({invalid} arquivo(s) de rodada inválido(s) ignorado(s))"
        return _blocked(base, motivo, **extra)
    path, report = rounds[0]
    trial = report.get("trial_id")
    ids = (trial,) if isinstance(trial, int) and not isinstance(trial, bool) else ()
    extra |= {"fonte": path.as_posix(), "trial_ids": ids}
    status = report.get("status")
    if status == "blocked_missing_d3":
        return _blocked(base, f"rodada registrada como bloqueada: {NO_ANNOTATION}", **extra)
    summary = report.get("summary") if isinstance(report.get("summary"), Mapping) else {}
    value = _number(summary.get("max_absolute_error_s"))
    detalhes = {
        key: summary.get(key)
        for key in (
            "matched_events",
            "within_tolerance",
            "outside_tolerance",
            "missing_automatic",
            "unexpected_automatic",
        )
    }
    if status == "passed" and report.get("passed") is True:
        return Section(
            **base,
            valor=value,
            status=Status.APROVADO,
            motivo="todas as ocorrências dentro da tolerância",
            detalhes=detalhes,
            **extra,
        )
    motivo = "rodada reprovada"
    if report.get("consistency_issues"):
        motivo += " (inconsistências D→E a revisar)"
    if detalhes.get("missing_automatic") or detalhes.get("unexpected_automatic"):
        motivo += " (eventos ausentes ou extras)"
    return Section(
        **base, valor=value, status=Status.PENDENTE, motivo=motivo, detalhes=detalhes, **extra
    )


# --- US-15: sequência de visitação ---------------------------------------------------------


def read_sequence_comparison(root: Path) -> Section:
    """US-15: concordância da sequência de buracos checados >= 0,95."""
    base = {
        "historia": "US-15",
        "metrica": "concordância da sequência de buracos checados com D3",
        "criterio": f">= {SEQUENCE_AGREEMENT_THRESHOLD:g} (fração de posições coincidentes)",
        "limiar": SEQUENCE_AGREEMENT_THRESHOLD,
        "sentido": Direction.MINIMO,
    }
    paths = _latest(Path(root).glob("sequence-*/comparacao.json"))
    if not paths:
        return _blocked(
            base, f"nenhuma comparação de `barnes events sequence --annotations`; {NO_ANNOTATION}"
        )
    path = paths[0]
    report = _json(path)
    extra = {"fonte": path.as_posix(), "rodadas": len(paths)}
    if report is None or report.get("story") != "US-15":
        return _blocked(base, f"comparação ilegível: {path.as_posix()}", **extra)
    trial = report.get("trial_id")
    if isinstance(trial, int) and not isinstance(trial, bool):
        extra["trial_ids"] = (trial,)
    status = report.get("status")
    value = _number(report.get("agreement"))
    if status == "blocked_missing_d3":
        return _blocked(base, f"comparação registrada como bloqueada: {NO_ANNOTATION}", **extra)
    if status == "passed" and report.get("passed") is True and value is not None:
        return Section(
            **base, valor=value, status=Status.APROVADO, motivo="sequência concordante", **extra
        )
    return Section(
        **base,
        valor=value,
        status=Status.PENDENTE,
        motivo="concordância abaixo do critério",
        **extra,
    )


# --- US-16/US-17: sem ferramenta de comparação --------------------------------------------


def not_performed(historia: str, metrica: str, criterio: str) -> Section:
    """Seção de uma comparação que nunca foi feita: bloqueada, com a causa (RN02)."""
    return Section(
        historia=historia,
        metrica=metrica,
        criterio=criterio,
        limiar=None,
        sentido=None,
        valor=None,
        status=Status.BLOQUEADO,
        motivo=f"comparação não realizada: {NO_ANNOTATION}; não há ferramenta de comparação",
    )


# --- US-18: distância ----------------------------------------------------------------------


def read_distance_round(root: Path) -> Section:
    """US-18: r de Pearson entre a distância automática e a manual >= 0,95."""
    base = {
        "historia": "US-18",
        "metrica": "r de Pearson da distância automática com a medida manual",
        "criterio": f"r >= {R_THRESHOLD:g}",
        "limiar": R_THRESHOLD,
        "sentido": Direction.MINIMO,
    }
    paths = _latest(Path(root).glob("distance-*/correlacao.json"))
    if not paths:
        return _blocked(
            base, f"nenhuma rodada de `barnes metrics distance-validate`; {NO_ANNOTATION}"
        )
    path = paths[0]
    record = _json(path)
    extra = {"fonte": path.as_posix(), "rodadas": len(paths)}
    if record is None:
        return _blocked(base, f"rodada ilegível: {path.as_posix()}", **extra)
    status = record.get("status")
    if status == "bloqueado":
        return _blocked(base, f"rodada bloqueada: {record.get('motivo') or NO_ANNOTATION}", **extra)
    value = _number(record.get("r"))
    extra["trial_ids"] = _ids(record.get("pares"))
    extra["detalhes"] = {
        "n": record.get("n"),
        "vies_medio_cm": record.get("vies_medio_cm"),
        "erro_relativo_medio": record.get("erro_relativo_medio"),
    }
    if status == "aprovado" and record.get("aprovado") is True and value is not None:
        return Section(
            **base, valor=value, status=Status.APROVADO, motivo="r acima do critério", **extra
        )
    return Section(
        **base, valor=value, status=Status.PENDENTE, motivo="r abaixo do critério", **extra
    )


# --- US-21: estratégia ---------------------------------------------------------------------


def read_strategy_round(root: Path) -> Section:
    """US-21: kappa >= 0,70 no subconjunto de **avaliação** (a calibração não conta)."""
    base = {
        "historia": "US-21",
        "metrica": "kappa de Cohen entre a estratégia da regra (US-20) e o observador",
        "criterio": f"kappa >= {KAPPA_THRESHOLD:g} no subconjunto de avaliação",
        "limiar": KAPPA_THRESHOLD,
        "sentido": Direction.MINIMO,
    }
    rounds = [(p, _json(p)) for p in _latest(Path(root).glob("agreement-*/rodada.json"))]
    rounds = [(p, r) for p, r in rounds if r is not None]
    if not rounds:
        return _blocked(base, f"nenhuma rodada de `barnes strategy agreement`; {NO_ANNOTATION}")
    evaluation = [(p, r) for p, r in rounds if r.get("subconjunto") == "avaliacao"]
    if not evaluation:
        latest_path, latest = rounds[0]
        if latest.get("status") == "bloqueado":
            return _blocked(
                base,
                f"rodada bloqueada: {latest.get('motivo') or NO_ANNOTATION}",
                fonte=latest_path.as_posix(),
                rodadas=len(rounds),
            )
        return Section(
            **base,
            valor=_number(latest.get("kappa")),
            status=Status.PENDENTE,
            motivo="só há rodadas de calibração; o aceite é medido no subconjunto de avaliação",
            fonte=latest_path.as_posix(),
            rodadas=len(rounds),
            trial_ids=_ids(latest.get("pares")),
        )
    path, record = evaluation[0]
    extra = {"fonte": path.as_posix(), "rodadas": len(rounds)}
    if record.get("status") == "bloqueado":
        return _blocked(base, f"rodada bloqueada: {record.get('motivo') or NO_ANNOTATION}", **extra)
    value = _number(record.get("kappa"))
    extra["trial_ids"] = _ids(record.get("pares"))
    extra["detalhes"] = {"n": record.get("n"), "aviso_otimismo": record.get("aviso_otimismo")}
    if record.get("status") == "aprovado" and record.get("aprovado") is True and value is not None:
        motivo = "kappa acima do critério"
        if record.get("aviso_otimismo"):
            motivo += " (com aviso de resultado otimista: avaliação repetida)"
        return Section(**base, valor=value, status=Status.APROVADO, motivo=motivo, **extra)
    return Section(
        **base, valor=value, status=Status.PENDENTE, motivo="kappa abaixo do critério", **extra
    )


# --- Relatório -----------------------------------------------------------------------------


@dataclass(frozen=True)
class SourceRoots:
    """Onde cada fonte grava as rodadas (os padrões dos comandos de cada história)."""

    pose: Path = Path("data/pose/evaluations")
    calibration: Path = Path("data/calibration/events")
    events: Path = Path("data/events")
    distance: Path = Path("data/validation/distance")
    strategy: Path = Path("data/validation/strategy")

    @classmethod
    def under(cls, data_dir: Path) -> SourceRoots:
        data_dir = Path(data_dir)
        return cls(
            pose=data_dir / "pose" / "evaluations",
            calibration=data_dir / "calibration" / "events",
            events=data_dir / "events",
            distance=data_dir / "validation" / "distance",
            strategy=data_dir / "validation" / "strategy",
        )


def collect_sections(roots: SourceRoots) -> list[Section]:
    """As oito validações do card, na ordem das histórias (SCRUM-302)."""
    return [
        read_pose_evaluation(roots.pose),
        read_event_calibration(roots.calibration, "descoberta"),
        read_event_calibration(roots.calibration, "entrada"),
        read_sequence_comparison(roots.events),
        not_performed(
            "US-16", "latência ao alvo contra a cronometragem manual", "|erro| <= 1 s (CARDS RN01)"
        ),
        not_performed(
            "US-17",
            "contagem de erros contra a contagem manual",
            "|diferença| <= 1 erro (CARDS RN01)",
        ),
        read_distance_round(roots.distance),
        read_strategy_round(roots.strategy),
    ]


def overall_status(sections: Sequence[Section]) -> Status:
    """`aprovado` só com todas as seções aprovadas; senão pendente (se houver) ou bloqueado."""
    statuses = {section.status for section in sections}
    if sections and statuses == {Status.APROVADO}:
        return Status.APROVADO
    return Status.PENDENTE if Status.PENDENTE in statuses else Status.BLOQUEADO


@dataclass(frozen=True)
class FpsTrial:
    """Trial comparado cujo vídeo tem fps variável (US-01)."""

    trial_id: int
    filename: str | None
    historias: tuple[str, ...]


@dataclass(frozen=True)
class FpsSection:
    """Trials das comparações com fps variável (RN03, SCRUM-304).

    Attributes:
        verificado: Se a marca de fps foi consultada (o banco estava acessível).
        trials: Os trials com `trials.fps_is_variable`.
        comparados: Quantos trials distintos entraram em alguma comparação.
        motivo: Por que não foi verificado, quando não foi.
    """

    verificado: bool
    trials: tuple[FpsTrial, ...]
    comparados: int
    motivo: str | None = None


FPS_CAVEAT = (
    "As tolerâncias de tempo (0,5 s na descoberta, 0,3 s na entrada) e as velocidades "
    "pressupõem fps constante. Nestes trials os tempos são aproximados (US-01 RN03): uma "
    "comparação aprovada vale com essa ressalva, e uma reprovada pode ser efeito da base "
    "temporal."
)


@dataclass(frozen=True)
class TrialFps:
    """O que o banco diz de um trial comparado (`db.concordancia.trials_fps`)."""

    trial_id: int
    filename: str | None
    trial_key: str
    fps_is_variable: bool


FpsLookup = Callable[[tuple[int, ...], tuple[str, ...]], Sequence[TrialFps]]


def fps_variable_section(sections: Sequence[Section], lookup: FpsLookup | None) -> FpsSection:
    """Cruza os trials das comparações com a marca `trials.fps_is_variable` (SCRUM-304).

    Args:
        sections: As seções do relatório.
        lookup: Recebe (ids, chaves de hash da US-08) e devolve os trials encontrados.
            `None` = banco indisponível: a seção diz que não foi verificado.
    """
    ids = tuple(sorted({i for s in sections for i in s.trial_ids}))
    keys = tuple(sorted({k for s in sections for k in s.trial_keys}))
    if not ids and not keys:
        return FpsSection(verificado=True, trials=(), comparados=0)
    if lookup is None:
        return FpsSection(
            verificado=False,
            trials=(),
            comparados=len(ids) + len(keys),
            motivo="banco indisponível: a marca de fps variável não pôde ser consultada",
        )
    found = list(lookup(ids, keys))
    trials = tuple(
        FpsTrial(
            trial_id=row.trial_id,
            filename=row.filename,
            historias=tuple(
                s.historia
                for s in sections
                if row.trial_id in s.trial_ids or row.trial_key in s.trial_keys
            ),
        )
        for row in sorted(found, key=lambda row: row.trial_id)
        if row.fps_is_variable
    )
    return FpsSection(verificado=True, trials=trials, comparados=len(found))


@dataclass(frozen=True)
class ConcordanceReport:
    """O relatório inteiro (SCRUM-305/306)."""

    secoes: tuple[Section, ...]
    fps: FpsSection
    versao_definicoes: str | None
    gerado_em: str
    status_geral: Status = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "status_geral", overall_status(self.secoes))

    @property
    def pendencias(self) -> tuple[Section, ...]:
        return tuple(s for s in self.secoes if s.status is not Status.APROVADO)

    def as_record(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "historia": "US-29",
            "gerado_em": self.gerado_em,
            "versao_definicoes": self.versao_definicoes,
            "g3_fechado": False,
            "limiares_calibrados_contra_anotacao_humana": False,
            "status_geral": self.status_geral.value,
            "secoes": [s.as_record() for s in self.secoes],
            "pendencias": [s.historia for s in self.pendencias],
            "fps_variavel": {
                "verificado": self.fps.verificado,
                "motivo": self.fps.motivo,
                "comparados": self.fps.comparados,
                "trials": [asdict(t) for t in self.fps.trials],
                "ressalva": FPS_CAVEAT,
            },
        }


def _cell(text: str) -> str:
    """Texto seguro para uma célula de tabela Markdown (a barra vertical é escapada)."""
    return text.replace("|", "\\|").replace("\n", " ")


def _fmt(value: float | None) -> str:
    return "—" if value is None else f"{value:.4g}"


def _gap(section: Section) -> str:
    diff = section.diferenca
    if diff is None:
        return "—"
    if section.sentido is Direction.MINIMO:
        return f"falta {-diff:.4g}" if diff < 0 else f"+{diff:.4g}"
    if diff > 0 or (section.sentido is Direction.MAXIMO_ESTRITO and diff == 0):
        return f"excede {diff:.4g}"
    return f"{diff:.4g}"


STATUS_LABEL = {
    Status.APROVADO: "aprovado",
    Status.PENDENTE: "pendente (reprovado)",
    Status.BLOQUEADO: "bloqueado (sem referência)",
}


def render_markdown(report: ConcordanceReport) -> str:
    """O relatório em Markdown, para `docs/relatorio-concordancia.md` (SCRUM-307)."""
    lines = [
        "# Relatório de concordância humano-máquina (US-29)",
        "",
        f"Gerado em {report.gerado_em} por `barnes report concordancia`. Não edite à mão:",
        "gere de novo depois de cada rodada de validação.",
        "",
        f"**Status geral: {STATUS_LABEL[report.status_geral]}.**",
        "",
        "## Declarações",
        "",
        f"- Definições em uso: `versao_definicoes = {report.versao_definicoes}`.",
        (
            "- **O portão G3 não foi fechado**: `docs/definicoes-metricas.md` continua RASCUNHO, "
            "sem aceite escrito do laboratório."
        ),
        (
            "- **Nenhum limiar foi calibrado contra anotação humana.** Os limiares são decisões da "
            "equipe (`docs/decisoes-sem-laboratorio.md`)."
        ),
        (
            "- Este relatório só consolida rodadas já registradas pelas outras histórias; nenhuma "
            "comparação é feita aqui. Uma seção só sai aprovada se a rodada mais recente da fonte "
            "foi uma comparação real aprovada."
        ),
        (
            "- A comparação de hazard ratios automáticos × manuais (US-25, cenário 2) também "
            "depende de um `trials.csv` manual e não foi feita (§5.1)."
        ),
        "",
        "## Resumo",
        "",
        "| História | Métrica | Critério | Valor obtido | Diferença | Status |",
        "|---|---|---|---:|---:|---|",
    ]
    for s in report.secoes:
        lines.append(
            f"| {s.historia} | {_cell(s.metrica)} | {_cell(s.criterio)} | {_fmt(s.valor)} | {_gap(s)} "
            f"| {STATUS_LABEL[s.status]} |"
        )
    lines += ["", "## Seções", ""]
    for s in report.secoes:
        lines += [f"### {s.historia} — {s.metrica}", ""]
        lines.append(f"- Critério: {s.criterio}.")
        lines.append(f"- Valor obtido: {_fmt(s.valor)} · diferença para o critério: {_gap(s)}.")
        lines.append(f"- Status: **{STATUS_LABEL[s.status]}** — {s.motivo}.")
        lines.append(
            f"- Rodadas encontradas: {s.rodadas}" + (f" · fonte: `{s.fonte}`" if s.fonte else "")
        )
        details = {k: v for k, v in s.detalhes.items() if v is not None}
        if details:
            lines.append("- Detalhes: " + ", ".join(f"{k} = {v}" for k, v in details.items()) + ".")
        lines.append("")
    lines += ["## Pendências abertas", ""]
    if report.pendencias:
        for s in report.pendencias:
            gap = _gap(s)
            lines.append(
                f"- **{s.historia}** ({STATUS_LABEL[s.status]}): {s.motivo}"
                + ("" if gap == "—" else f"; diferença para o critério: {gap}")
                + "."
            )
    else:
        lines.append("Nenhuma: todas as seções aprovadas.")
    lines += ["", "## Trials com fps variável", "", FPS_CAVEAT, ""]
    fps = report.fps
    if not fps.verificado:
        lines.append(f"Não verificado: {fps.motivo}.")
    elif fps.comparados == 0:
        lines.append("Nenhum trial entrou em comparação, então não há trial a sinalizar.")
    elif not fps.trials:
        lines.append(f"Nenhum dos {fps.comparados} trial(s) comparado(s) tem fps variável.")
    else:
        lines += ["| Trial | Arquivo | Usado em |", "|---|---|---|"]
        for trial in fps.trials:
            lines.append(
                f"| #{trial.trial_id} | {_cell(trial.filename or '—')} | {', '.join(trial.historias) or '—'} |"
            )
    lines += [
        "",
        "## Revisão com a equipe (SCRUM-308)",
        "",
        (
            "Antes de anexar este relatório à ata de aceite, a equipe revisa cada seção e cada "
            "pendência. É um passo de pessoas, não de código: registrar aqui a data e quem "
            "revisou."
        ),
        "",
        "| Data | Revisado por | Observações |",
        "|---|---|---|",
        "| | | |",
        "",
    ]
    return "\n".join(lines)
