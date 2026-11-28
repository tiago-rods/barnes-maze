"""US-24 Cenário 3 / RN05: a similaridade só roda sob demanda, nunca no pipeline.

Nenhum módulo do pipeline por trial (CLI de métricas e eventos, jobs web como o
`trial_metrics`) pode importar a similaridade nem o DTW. Só a chamam o comando
`barnes longitudinal similarity` (`cli_longitudinal`) e o job web sob demanda
`similarity_jobs`, os dois pela função de serviço `longitudinal.run.compute_similarity`.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SIMILARITY_MODULES = (
    "barnes.longitudinal.similarity",
    "barnes.longitudinal.run",
    "barnes.cli_longitudinal",
    "dtaidistance",
)
ALLOWED = {
    REPO_ROOT / "src" / "barnes" / "cli.py",  # só registra o comando
    REPO_ROOT / "src" / "barnes" / "cli_longitudinal.py",
    REPO_ROOT / "src" / "barnes" / "longitudinal" / "similarity.py",
    REPO_ROOT / "src" / "barnes" / "longitudinal" / "run.py",
    # Job sob demanda: só roda quando o operador clica em "Calcular" no Dashboard.
    REPO_ROOT / "web" / "backend" / "app" / "jobs" / "similarity_jobs.py",
}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def _touches_similarity(names: set[str]) -> bool:
    return any(
        name == module or name.startswith(f"{module}.")
        for name in names
        for module in SIMILARITY_MODULES
    )


def test_no_pipeline_module_imports_the_similarity():
    sources = [*(REPO_ROOT / "src" / "barnes").rglob("*.py"), *(REPO_ROOT / "web").rglob("*.py")]
    offenders = [
        str(path.relative_to(REPO_ROOT))
        for path in sources
        if path not in ALLOWED and _touches_similarity(_imports(path))
    ]
    assert offenders == []


def test_trial_metrics_job_does_not_compute_similarity():
    job = REPO_ROOT / "web" / "backend" / "app" / "jobs" / "trial_metrics_jobs.py"
    assert job.is_file()
    assert not _touches_similarity(_imports(job))
    assert "similarity" not in job.read_text(encoding="utf-8")


def test_cli_registers_the_command_only_as_its_own_entry():
    assert _imports(REPO_ROOT / "src" / "barnes" / "cli.py") & set(SIMILARITY_MODULES) == {
        "barnes.cli_longitudinal"
    }


def test_loading_the_cli_does_not_load_the_dtw():
    """Importar a CLI inteira (todos os comandos) não carrega o DTW: import tardio."""
    code = (
        "import sys, barnes.cli, barnes.longitudinal.similarity; "
        "print('dtaidistance' in sys.modules)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=REPO_ROOT
    )
    assert result.stdout.strip() == "False"
