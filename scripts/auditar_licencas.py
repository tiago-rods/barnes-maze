"""Auditoria de licenças da distribuição (US-30) → `docs/licencas.md`.

Uso, na raiz do repositório e com o ambiente sincronizado com os extras da máquina:

    uv run --no-sync python scripts/auditar_licencas.py [--saida docs/licencas.md]

Sem dependência nova:

- **Python:** o conjunto de pacotes de cada grupo (bloco principal, cada extra, grupo
  dev) vem do `uv.lock`, com o fecho transitivo e os extras pedidos (ex.:
  `psycopg[binary]`). A licença vem dos metadados do pacote **instalado**
  (`License-Expression`, `License` curto ou classificadores). Pacote do lock que não
  está instalado nesta máquina (ex.: o extra `pose` sem GPU) sai como "não instalado".
- **npm:** o `package-lock.json` do front, separando o que vai para o build (fecho das
  `dependencies` do `package.json`) do que é só ferramenta de build (`devDependencies`).

Licenças fora do conjunto permissivo (GPL, LGPL, AGPL, SSPL, MPL, EPL, desconhecida)
são listadas à parte, para revisão. O texto fixo do documento (decisões e exceções
declaradas) fica em `CABECALHO` abaixo; o resto é gerado.
"""

from __future__ import annotations

import argparse
import json
import re
import tomllib
from collections.abc import Iterable
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "barnes"
GROUPS = ("principal", "anotacao", "web", "longitudinal", "pose", "gui", "dev")
DISTRIBUTED = {"principal", "anotacao", "web", "longitudinal", "pose"}
REVIEW = re.compile(r"\b(A?GPL|LGPL|SSPL|MPL|EPL|CDDL|BUSL|Commercial|Proprietary)", re.IGNORECASE)

CABECALHO = """# Licenças da distribuição (US-30)

Gerado por `scripts/auditar_licencas.py` em {data}. Não edite as tabelas à mão: gere de
novo depois de mudar o `uv.lock` ou o `package-lock.json`. Decisões em
[`decisoes-sem-laboratorio.md`](decisoes-sem-laboratorio.md) §20.

## Resumo e exceções declaradas

- **Regra:** dependências da distribuição só BSD, MIT, Apache-2.0 (ou equivalentes
  permissivas: ISC, PSF, PostgreSQL, Unlicense), com as exceções declaradas abaixo.
  Nenhuma GPL ou AGPL na distribuição.
- **psycopg (LGPL-3.0) — exceção declarada.** Driver do PostgreSQL, usado como
  biblioteca e **sem modificação**. A LGPL permite isso numa distribuição com outra
  licença, desde que a biblioteca possa ser trocada pelo usuário (ela é instalada pelo
  `uv` como pacote separado). `psycopg-binary` traz a `libpq` do PostgreSQL
  (PostgreSQL License) e o mesmo LGPL do psycopg.
- **MPL-2.0 (`tqdm`, `certifi`; no front, `lightningcss`) — exceção declarada.** A
  MPL é copyleft só **por arquivo**: usar os pacotes sem modificar os arquivos deles é
  compatível com uma distribuição sob outra licença. `lightningcss` só roda no build do
  CSS (via `@tailwindcss/vite`) e não entra no código entregue ao navegador.
- **Fila de jobs: Redis trocado.** Desde a 7.4 o Redis usa RSAL/SSPL/AGPL. O
  `docker-compose.yml` de desenvolvimento usa o **Valkey** (BSD-3). No laboratório, a
  opção decidida era o Garnet (Microsoft, MIT), mas ele **não é compatível** com o RQ
  (sem Redis Streams; teste de 28/11/2026): o plano B é o Valkey via Podman ou WSL. O
  cliente Python `redis` (redis-py) continua MIT.
- **PySide6 (LGPL-3.0) — fora da distribuição.** Só no extra `gui`, que não é instalado
  pelo `scripts/instalar.ps1` nem usado pelo produto.
- **Pose: SLEAP-NN (BSD-3), PyTorch e torchvision (BSD-3).** O extra `pose` só é
  instalado na máquina com GPU NVIDIA. As dependências transitivas dele só são
  auditadas numa máquina em que o extra está instalado (ver a seção do grupo `pose`).
- **YOLO-pose / Ultralytics (AGPL-3.0): não é usado** (SCRUM-316). A abordagem de pose
  é o SLEAP-NN; por isso a condição de licenciamento AGPL do card **não se aplica** à
  distribuição. Adotar YOLO-pose mudaria isso, e a decisão seria do cliente.
- **Docker Desktop** é pago para uso comercial em organizações grandes (mais de 250
  funcionários ou US$ 10 milhões de receita), o que pode incluir o LNBio/CNPEM. Por isso
  o laboratório usa **PostgreSQL nativo** (PostgreSQL License) e a fila fora do Docker
  Desktop. Docker continua só no desenvolvimento.
- **Front (npm):** o build estático (`web/frontend/dist`) inclui só as `dependencies`
  do `package.json`; as `devDependencies` (Vite, TypeScript, oxlint) são ferramentas de
  build e não vão para o laboratório.
"""


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _lock_index(lock: dict) -> dict[str, dict]:
    return {_norm(pkg["name"]): pkg for pkg in lock["package"]}


def _closure(index: dict[str, dict], seeds: Iterable[dict]) -> set[str]:
    """Fecho transitivo, com os extras pedidos em cada aresta (marcadores ignorados)."""
    seen: set[str] = set()
    stack = list(seeds)
    while stack:
        dep = stack.pop()
        name = _norm(dep["name"])
        if name == PROJECT:
            continue
        pkg = index.get(name)
        if pkg is None:
            continue
        extras = tuple(dep.get("extra", ()))
        key = name
        if key not in seen:
            seen.add(key)
            stack.extend(pkg.get("dependencies", []))
        for extra in extras:
            stack.extend(pkg.get("optional-dependencies", {}).get(extra, []))
    return seen


def python_groups(lock_path: Path) -> dict[str, set[str]]:
    """Pacotes de cada grupo; cada extra/dev lista só o que ele acrescenta ao principal."""
    lock = tomllib.loads(lock_path.read_text(encoding="utf-8"))
    index = _lock_index(lock)
    root = index[PROJECT]
    main = _closure(index, root.get("dependencies", []))
    groups = {"principal": main}
    for extra, deps in root.get("optional-dependencies", {}).items():
        groups[extra] = _closure(index, deps) - main
    for group, deps in root.get("dev-dependencies", {}).items():
        groups[group] = _closure(index, deps) - main
    return groups


def _license_of(dist: metadata.Distribution) -> str:
    meta = dist.metadata
    expression = meta.get("License-Expression")
    if expression:
        return expression.strip()
    classifiers = [
        c.split("::")[-1].strip()
        for c in meta.get_all("Classifier") or []
        if c.startswith("License ::") and "OSI Approved" in c and c.count("::") >= 2
    ]
    text = (meta.get("License") or "").strip()
    if text and len(text) <= 60 and "\n" not in text:
        return text
    if classifiers:
        return " / ".join(dict.fromkeys(classifiers))
    if text:
        first = text.splitlines()[0].strip()
        return (first[:57] + "...") if len(first) > 60 else first
    return "desconhecida"


def installed_licenses() -> dict[str, tuple[str, str]]:
    found = {}
    for dist in metadata.distributions():
        name = dist.metadata.get("Name")
        if name:
            found[_norm(name)] = (dist.version, _license_of(dist))
    return found


def npm_packages(lock_path: Path) -> tuple[list[tuple[str, str, str]], list[tuple[str, str, str]]]:
    """(build, ferramentas): pacotes do bundle e só de build, com versão e licença."""
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    packages = lock["packages"]
    root = packages[""]

    def resolve(name: str, parent: str) -> str | None:
        base = parent
        while True:
            candidate = f"{base}/node_modules/{name}" if base else f"node_modules/{name}"
            if candidate in packages:
                return candidate
            if not base:
                return None
            cut = base.rfind("/node_modules/")
            base = base[:cut] if cut >= 0 else ""

    shipped: set[str] = set()
    stack = [(name, "") for name in root.get("dependencies", {})]
    while stack:
        name, parent = stack.pop()
        path = resolve(name, parent)
        if path is None or path in shipped:
            continue
        shipped.add(path)
        for child in {
            **packages[path].get("dependencies", {}),
            **packages[path].get("peerDependencies", {}),
        }:
            stack.append((child, path))

    def row(path: str) -> tuple[str, str, str]:
        info = packages[path]
        name = info.get("name") or path.rsplit("node_modules/", 1)[-1]
        return name, info.get("version", "?"), str(info.get("license") or "desconhecida")

    build = sorted({row(p) for p in shipped})
    tools = sorted({row(p) for p in packages if p and p not in shipped})
    return build, tools


def _needs_review(license_text: str) -> bool:
    return license_text == "desconhecida" or bool(REVIEW.search(license_text))


def render(groups, installed, npm_build, npm_tools) -> str:
    lines = [CABECALHO.format(data=datetime.now(UTC).strftime("%Y-%m-%d"))]
    review = []
    for group in GROUPS:
        for name in sorted(groups.get(group, ())):
            version, lic = installed.get(name, ("—", "não instalado nesta máquina"))
            if name in installed and _needs_review(lic):
                review.append((group, name, version, lic))
    for name, version, lic in npm_build:
        if _needs_review(lic):
            review.append(("npm (build)", name, version, lic))
    lines += ["## Licenças para revisão", ""]
    if review:
        lines += [
            "| Grupo | Pacote | Versão | Licença | Na distribuição? |",
            "|---|---|---|---|---|",
        ]
        for group, name, version, lic in review:
            shipped = "sim" if group in DISTRIBUTED or group == "npm (build)" else "não"
            lines.append(f"| {group} | {name} | {version} | {lic} | {shipped} |")
    else:
        lines.append("Nenhuma.")
    lines += [
        "",
        "Toda linha acima precisa estar coberta por uma exceção declarada no resumo, ou ser",
        "de um grupo fora da distribuição (`gui`, `dev`). Uma linha nova sem exceção é um",
        "bloqueio da US-30: revise antes de distribuir.",
        "",
    ]
    titles = {
        "principal": "Bloco principal (sempre instalado)",
        "anotacao": "Extra `anotacao` (leitura do .slp)",
        "web": "Extra `web` (assistente web e fila)",
        "longitudinal": "Extra `longitudinal` (DTW)",
        "pose": "Extra `pose` (SLEAP-NN, PyTorch; só na máquina com GPU NVIDIA)",
        "gui": "Extra `gui` (PySide6) — fora da distribuição",
        "dev": "Grupo `dev` (testes e lint) — fora da distribuição",
    }
    for group in GROUPS:
        names = sorted(groups.get(group, ()))
        lines += [f"## Python — {titles[group]}", ""]
        if not names:
            lines += ["Nada além do bloco principal.", ""]
            continue
        lines += ["| Pacote | Versão | Licença |", "|---|---|---|"]
        for name in names:
            missing = (
                "não instalado nesta máquina"
                if group in {"pose", "gui"}
                else "não instalado aqui (marcador de plataforma ou de versão do Python)"
            )
            version, lic = installed.get(name, ("—", missing))
            lines.append(f"| {name} | {version} | {lic} |")
        lines.append("")
    lines += [
        "## npm — incluído no build do front",
        "",
        "| Pacote | Versão | Licença |",
        "|---|---|---|",
    ]
    lines += [f"| {n} | {v} | {lic} |" for n, v, lic in npm_build]
    lines += [
        "",
        "## npm — só ferramentas de build (não distribuídas)",
        "",
        "| Pacote | Versão | Licença |",
        "|---|---|---|",
    ]
    lines += [f"| {n} | {v} | {lic} |" for n, v, lic in npm_tools]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--saida", type=Path, default=ROOT / "docs" / "licencas.md")
    args = parser.parse_args()
    groups = python_groups(ROOT / "uv.lock")
    npm_build, npm_tools = npm_packages(ROOT / "web" / "frontend" / "package-lock.json")
    text = render(groups, installed_licenses(), npm_build, npm_tools)
    args.saida.write_text(text, encoding="utf-8")
    print(f"Licenças: {args.saida}")


if __name__ == "__main__":
    main()
