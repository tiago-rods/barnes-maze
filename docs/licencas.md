# Licenças da distribuição (US-30)

Gerado por `scripts/auditar_licencas.py` em 2026-11-28. Não edite as tabelas à mão: gere de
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

## Licenças para revisão

| Grupo | Pacote | Versão | Licença | Na distribuição? |
|---|---|---|---|---|
| principal | psycopg | 3.3.6 | LGPL-3.0-only | sim |
| principal | psycopg-binary | 3.3.6 | LGPL-3.0-only | sim |
| anotacao | tqdm | 4.70.1 | MPL-2.0 AND MIT | sim |
| pose | certifi | 2026.7.22 | MPL-2.0 | sim |
| pose | tqdm | 4.70.1 | MPL-2.0 AND MIT | sim |
| dev | certifi | 2026.7.22 | MPL-2.0 | não |
| npm (build) | lightningcss | 1.33.0 | MPL-2.0 | sim |

Toda linha acima precisa estar coberta por uma exceção declarada no resumo, ou ser
de um grupo fora da distribuição (`gui`, `dev`). Uma linha nova sem exceção é um
bloqueio da US-30: revise antes de distribuir.

## Python — Bloco principal (sempre instalado)

| Pacote | Versão | Licença |
|---|---|---|
| annotated-doc | 0.0.5 | MIT |
| cloudpickle | 3.1.2 | BSD-3-Clause |
| colorama | 0.4.6 | BSD License |
| contourpy | 1.3.3 | BSD License |
| cycler | 0.12.1 | BSD License |
| duckdb | 1.5.5 | MIT License |
| fonttools | 4.66.0 | MIT |
| formulaic | 1.2.2 | MIT |
| interface-meta | 2.0.1 | MIT |
| joblib | 1.6.0 | BSD-3-Clause |
| kiwisolver | 1.5.1 | BSD License |
| markdown-it-py | 4.2.0 | MIT License |
| matplotlib | 3.11.2 | Python Software Foundation License |
| mdurl | 0.1.2 | MIT License |
| narwhals | 2.26.0 | MIT |
| numpy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| opencv-python | 5.0.0.93 | Apache 2.0 |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause |
| pandas | 3.0.6 | BSD License |
| patsy | 1.0.3 | 2-clause BSD |
| pillow | 12.3.0 | MIT-CMU |
| psycopg | 3.3.6 | LGPL-3.0-only |
| psycopg-binary | 3.3.6 | LGPL-3.0-only |
| pyarrow | 25.0.1 | Apache-2.0 |
| pygments | 2.21.0 | BSD-2-Clause |
| pyparsing | 3.3.3 | MIT |
| python-dateutil | 2.9.0.post0 | Dual License |
| python-dotenv | 1.2.4 | BSD-3-Clause |
| pyyaml | 6.0.3 | MIT |
| rich | 15.0.0 | MIT |
| scikit-learn | 1.9.1 | BSD-3-Clause |
| scipy | 1.17.1 | BSD License |
| seaborn | 0.13.2 | BSD License |
| shapely | 2.1.2 | BSD 3-Clause |
| shellingham | 1.5.4 | ISC License |
| six | 1.17.0 | MIT |
| statsmodels | 0.15.0 | BSD-3-Clause |
| threadpoolctl | 3.7.0 | BSD-3-Clause |
| typer | 0.27.2 | MIT |
| typing-extensions | 4.16.0 | PSF-2.0 |
| tzdata | 2026.4 | Apache-2.0 |
| wrapt | 2.5.0 | BSD-2-Clause |

## Python — Extra `anotacao` (leitura do .slp)

| Pacote | Versão | Licença |
|---|---|---|
| aiohappyeyeballs | 2.7.1 | PSF-2.0 |
| aiohttp | 3.14.3 | Apache-2.0 AND MIT |
| aiosignal | 1.4.0 | Apache 2.0 |
| attrs | 26.1.0 | MIT |
| click | 8.5.0 | BSD-3-Clause |
| colorcet | 3.2.1 | CC-BY-4.0 |
| frozenlist | 1.8.0 | Apache-2.0 |
| fsspec | 2026.9.0 | BSD-3-Clause |
| h5py | 3.16.0 | BSD-3-Clause |
| hdmf | 6.2.0 | BSD-3-Clause |
| idna | 3.20 | BSD-3-Clause |
| imageio | 2.37.4 | BSD-2-Clause |
| imageio-ffmpeg | 0.6.0 | BSD-2-Clause |
| jsonschema | 4.26.0 | MIT |
| jsonschema-specifications | 2025.9.1 | MIT |
| lazy-loader | 0.6 | BSD-3-Clause |
| multidict | 6.9.1 | Apache License 2.0 |
| ndx-multisubjects | 0.1.1 | BSD-3-Clause |
| ndx-pose | 0.3.0 | BSD-3 |
| platformdirs | 4.12.0 | MIT |
| propcache | 0.5.4 | Apache-2.0 |
| pybind11 | 3.1.0 | BSD-3-Clause |
| pynwb | 4.2.0 | BSD-3-Clause |
| referencing | 0.37.0 | MIT |
| rich-click | 1.9.9 | MIT License |
| rpds-py | 2026.6.3 | MIT |
| ruamel-yaml | 0.19.1 | MIT |
| simplejson | 4.1.2 | MIT OR AFL-2.1 |
| skia-python | 138.0 | BSD License |
| sleap-io | 0.9.2 | BSD-3-Clause |
| tifffile | 2026.3.3 | BSD-3-Clause |
| tqdm | 4.70.1 | MPL-2.0 AND MIT |
| yarl | 1.25.1 | Apache-2.0 |

## Python — Extra `web` (assistente web e fila)

| Pacote | Versão | Licença |
|---|---|---|
| annotated-types | 0.8.0 | MIT |
| anyio | 4.15.1 | MIT |
| async-timeout | — | não instalado aqui (marcador de plataforma ou de versão do Python) |
| click | 8.5.0 | BSD-3-Clause |
| croniter | 7.0.0 | MIT |
| fastapi | 0.165.0 | MIT |
| h11 | 0.16.0 | MIT |
| httptools | 0.9.0 | MIT |
| idna | 3.20 | BSD-3-Clause |
| opentelemetry-api | 1.45.0 | Apache-2.0 |
| pydantic | 2.13.5 | MIT |
| pydantic-core | 2.46.5 | MIT |
| redis | 8.2.0 | MIT |
| rq | 3.0.0 | BSD-2-Clause |
| starlette | 1.10.0 | BSD-3-Clause |
| typing-inspection | 0.4.4 | MIT |
| uvicorn | 0.54.0 | BSD-3-Clause |
| uvloop | — | não instalado aqui (marcador de plataforma ou de versão do Python) |
| watchfiles | 1.3.0 | MIT |
| websockets | 17.4 | BSD-3-Clause |

## Python — Extra `longitudinal` (DTW)

| Pacote | Versão | Licença |
|---|---|---|
| dtaidistance | 2.5.1 | Apache-2.0 |
| similaritymeasures | 1.4.0 | MIT |

## Python — Extra `pose` (SLEAP-NN, PyTorch; só na máquina com GPU NVIDIA)

| Pacote | Versão | Licença |
|---|---|---|
| aiohappyeyeballs | 2.7.1 | PSF-2.0 |
| aiohttp | 3.14.3 | Apache-2.0 AND MIT |
| aiosignal | 1.4.0 | Apache 2.0 |
| annotated-types | 0.8.0 | MIT |
| antlr4-python3-runtime | — | não instalado nesta máquina |
| anyio | 4.15.1 | MIT |
| appnope | — | não instalado nesta máquina |
| argon2-cffi | — | não instalado nesta máquina |
| argon2-cffi-bindings | — | não instalado nesta máquina |
| arrow | — | não instalado nesta máquina |
| asttokens | — | não instalado nesta máquina |
| async-lru | — | não instalado nesta máquina |
| attrs | 26.1.0 | MIT |
| babel | — | não instalado nesta máquina |
| beautifulsoup4 | — | não instalado nesta máquina |
| bleach | — | não instalado nesta máquina |
| certifi | 2026.7.22 | MPL-2.0 |
| cffi | — | não instalado nesta máquina |
| charset-normalizer | — | não instalado nesta máquina |
| click | 8.5.0 | BSD-3-Clause |
| colorcet | 3.2.1 | CC-BY-4.0 |
| comm | — | não instalado nesta máquina |
| debugpy | — | não instalado nesta máquina |
| defusedxml | — | não instalado nesta máquina |
| executing | — | não instalado nesta máquina |
| fastjsonschema | — | não instalado nesta máquina |
| filelock | — | não instalado nesta máquina |
| fqdn | — | não instalado nesta máquina |
| frozenlist | 1.8.0 | Apache-2.0 |
| fsspec | 2026.9.0 | BSD-3-Clause |
| googleapis-common-protos | — | não instalado nesta máquina |
| h11 | 0.16.0 | MIT |
| h5py | 3.16.0 | BSD-3-Clause |
| hdmf | 6.2.0 | BSD-3-Clause |
| httpcore | 1.0.9 | BSD-3-Clause |
| httpx | 0.28.1 | BSD-3-Clause |
| hydra-core | — | não instalado nesta máquina |
| idna | 3.20 | BSD-3-Clause |
| imageio | 2.37.4 | BSD-2-Clause |
| imageio-ffmpeg | 0.6.0 | BSD-2-Clause |
| ipykernel | — | não instalado nesta máquina |
| ipython | — | não instalado nesta máquina |
| ipython-pygments-lexers | — | não instalado nesta máquina |
| ipywidgets | — | não instalado nesta máquina |
| isoduration | — | não instalado nesta máquina |
| jedi | — | não instalado nesta máquina |
| jinja2 | — | não instalado nesta máquina |
| json5 | — | não instalado nesta máquina |
| jsonpickle | — | não instalado nesta máquina |
| jsonpointer | — | não instalado nesta máquina |
| jsonschema | 4.26.0 | MIT |
| jsonschema-specifications | 2025.9.1 | MIT |
| jupyter | — | não instalado nesta máquina |
| jupyter-builder | — | não instalado nesta máquina |
| jupyter-client | — | não instalado nesta máquina |
| jupyter-console | — | não instalado nesta máquina |
| jupyter-core | — | não instalado nesta máquina |
| jupyter-events | — | não instalado nesta máquina |
| jupyter-lsp | — | não instalado nesta máquina |
| jupyter-server | — | não instalado nesta máquina |
| jupyter-server-terminals | — | não instalado nesta máquina |
| jupyterlab | — | não instalado nesta máquina |
| jupyterlab-pygments | — | não instalado nesta máquina |
| jupyterlab-server | — | não instalado nesta máquina |
| jupyterlab-widgets | — | não instalado nesta máquina |
| lark | — | não instalado nesta máquina |
| lazy-loader | 0.6 | BSD-3-Clause |
| lightning | — | não instalado nesta máquina |
| lightning-utilities | — | não instalado nesta máquina |
| linkify-it-py | — | não instalado nesta máquina |
| loguru | — | não instalado nesta máquina |
| markupsafe | — | não instalado nesta máquina |
| matplotlib-inline | — | não instalado nesta máquina |
| mdit-py-plugins | — | não instalado nesta máquina |
| mistune | — | não instalado nesta máquina |
| mpmath | — | não instalado nesta máquina |
| multidict | 6.9.1 | Apache License 2.0 |
| nbclient | — | não instalado nesta máquina |
| nbconvert | — | não instalado nesta máquina |
| nbformat | — | não instalado nesta máquina |
| ndx-multisubjects | 0.1.1 | BSD-3-Clause |
| ndx-pose | 0.3.0 | BSD-3 |
| nest-asyncio2 | — | não instalado nesta máquina |
| networkx | — | não instalado nesta máquina |
| notebook | — | não instalado nesta máquina |
| notebook-shim | — | não instalado nesta máquina |
| nvidia-cublas-cu12 | — | não instalado nesta máquina |
| nvidia-cuda-cupti-cu12 | — | não instalado nesta máquina |
| nvidia-cuda-nvrtc-cu12 | — | não instalado nesta máquina |
| nvidia-cuda-runtime-cu12 | — | não instalado nesta máquina |
| nvidia-cudnn-cu12 | — | não instalado nesta máquina |
| nvidia-cufft-cu12 | — | não instalado nesta máquina |
| nvidia-cufile-cu12 | — | não instalado nesta máquina |
| nvidia-curand-cu12 | — | não instalado nesta máquina |
| nvidia-cusolver-cu12 | — | não instalado nesta máquina |
| nvidia-cusparse-cu12 | — | não instalado nesta máquina |
| nvidia-cusparselt-cu12 | — | não instalado nesta máquina |
| nvidia-nccl-cu12 | — | não instalado nesta máquina |
| nvidia-nvjitlink-cu12 | — | não instalado nesta máquina |
| nvidia-nvtx-cu12 | — | não instalado nesta máquina |
| omegaconf | — | não instalado nesta máquina |
| opentelemetry-api | 1.45.0 | Apache-2.0 |
| opentelemetry-exporter-http-transport | — | não instalado nesta máquina |
| opentelemetry-exporter-otlp-common | — | não instalado nesta máquina |
| opentelemetry-exporter-otlp-proto-common | — | não instalado nesta máquina |
| opentelemetry-exporter-otlp-proto-http | — | não instalado nesta máquina |
| opentelemetry-proto | — | não instalado nesta máquina |
| opentelemetry-sdk | — | não instalado nesta máquina |
| opentelemetry-semantic-conventions | — | não instalado nesta máquina |
| overrides | — | não instalado nesta máquina |
| pandocfilters | — | não instalado nesta máquina |
| parso | — | não instalado nesta máquina |
| pexpect | — | não instalado nesta máquina |
| platformdirs | 4.12.0 | MIT |
| prometheus-client | — | não instalado nesta máquina |
| prompt-toolkit | — | não instalado nesta máquina |
| propcache | 0.5.4 | Apache-2.0 |
| protobuf | — | não instalado nesta máquina |
| psutil | — | não instalado nesta máquina |
| ptyprocess | — | não instalado nesta máquina |
| pure-eval | — | não instalado nesta máquina |
| pybind11 | 3.1.0 | BSD-3-Clause |
| pycparser | — | não instalado nesta máquina |
| pydantic | 2.13.5 | MIT |
| pydantic-core | 2.46.5 | MIT |
| pykalman | — | não instalado nesta máquina |
| pynwb | 4.2.0 | BSD-3-Clause |
| python-json-logger | — | não instalado nesta máquina |
| pytorch-lightning | — | não instalado nesta máquina |
| pywinpty | — | não instalado nesta máquina |
| pyzmq | — | não instalado nesta máquina |
| referencing | 0.37.0 | MIT |
| requests | — | não instalado nesta máquina |
| rfc3339-validator | — | não instalado nesta máquina |
| rfc3986-validator | — | não instalado nesta máquina |
| rfc3987-syntax | — | não instalado nesta máquina |
| rich-click | 1.9.9 | MIT License |
| rpds-py | 2026.6.3 | MIT |
| ruamel-yaml | 0.19.1 | MIT |
| scikit-base | — | não instalado nesta máquina |
| scikit-image | — | não instalado nesta máquina |
| send2trash | — | não instalado nesta máquina |
| setuptools | — | não instalado nesta máquina |
| simplejson | 4.1.2 | MIT OR AFL-2.1 |
| skia-python | 138.0 | BSD License |
| sleap-io | 0.9.2 | BSD-3-Clause |
| sleap-nn | — | não instalado nesta máquina |
| soupsieve | — | não instalado nesta máquina |
| stack-data | — | não instalado nesta máquina |
| sympy | — | não instalado nesta máquina |
| terminado | — | não instalado nesta máquina |
| textual | — | não instalado nesta máquina |
| tifffile | 2026.3.3 | BSD-3-Clause |
| tinycss2 | — | não instalado nesta máquina |
| torch | — | não instalado nesta máquina |
| torchmetrics | — | não instalado nesta máquina |
| torchvision | — | não instalado nesta máquina |
| tornado | — | não instalado nesta máquina |
| tqdm | 4.70.1 | MPL-2.0 AND MIT |
| traitlets | — | não instalado nesta máquina |
| triton | — | não instalado nesta máquina |
| typing-inspection | 0.4.4 | MIT |
| uri-template | — | não instalado nesta máquina |
| urllib3 | — | não instalado nesta máquina |
| wandb | — | não instalado nesta máquina |
| wcwidth | — | não instalado nesta máquina |
| webcolors | — | não instalado nesta máquina |
| webencodings | — | não instalado nesta máquina |
| websocket-client | — | não instalado nesta máquina |
| widgetsnbextension | — | não instalado nesta máquina |
| win32-setctime | — | não instalado nesta máquina |
| xxhash | — | não instalado nesta máquina |
| yarl | 1.25.1 | Apache-2.0 |

## Python — Extra `gui` (PySide6) — fora da distribuição

| Pacote | Versão | Licença |
|---|---|---|
| pyside6 | — | não instalado nesta máquina |
| pyside6-addons | — | não instalado nesta máquina |
| pyside6-essentials | — | não instalado nesta máquina |
| shiboken6 | — | não instalado nesta máquina |

## Python — Grupo `dev` (testes e lint) — fora da distribuição

| Pacote | Versão | Licença |
|---|---|---|
| anyio | 4.15.1 | MIT |
| certifi | 2026.7.22 | MPL-2.0 |
| h11 | 0.16.0 | MIT |
| httpcore | 1.0.9 | BSD-3-Clause |
| httpx | 0.28.1 | BSD-3-Clause |
| idna | 3.20 | BSD-3-Clause |
| iniconfig | 2.3.0 | MIT |
| pluggy | 1.6.0 | MIT |
| pytest | 9.1.1 | MIT |
| ruff | 0.16.9 | MIT |

## npm — incluído no build do front

| Pacote | Versão | Licença |
|---|---|---|
| @jridgewell/gen-mapping | 0.3.13 | MIT |
| @jridgewell/remapping | 2.3.5 | MIT |
| @jridgewell/resolve-uri | 3.1.3 | MIT |
| @jridgewell/sourcemap-codec | 1.6.0 | MIT |
| @jridgewell/trace-mapping | 0.3.31 | MIT |
| @oxc-project/types | 0.160.0 | MIT |
| @radix-ui/react-compose-refs | 1.1.5 | MIT |
| @radix-ui/react-label | 2.1.17 | MIT |
| @radix-ui/react-primitive | 2.2.0 | MIT |
| @radix-ui/react-slot | 1.5.0 | MIT |
| @reduxjs/toolkit | 2.15.0 | MIT |
| @rolldown/pluginutils | 1.1.1 | MIT |
| @standard-schema/spec | 1.1.0 | MIT |
| @standard-schema/utils | 0.3.0 | MIT |
| @tailwindcss/node | 4.3.5 | MIT |
| @tailwindcss/oxide | 4.3.5 | MIT |
| @tailwindcss/vite | 4.3.5 | MIT |
| @types/d3-array | 3.2.2 | MIT |
| @types/d3-color | 3.1.3 | MIT |
| @types/d3-ease | 3.0.2 | MIT |
| @types/d3-interpolate | 3.0.4 | MIT |
| @types/d3-path | 3.1.1 | MIT |
| @types/d3-scale | 4.0.9 | MIT |
| @types/d3-shape | 3.2.0 | MIT |
| @types/d3-time | 3.0.4 | MIT |
| @types/d3-timer | 3.0.2 | MIT |
| @types/node | 26.6.11 | MIT |
| @types/react | 19.3.3 | MIT |
| @types/react-dom | 19.3.0 | MIT |
| @types/use-sync-external-store | 0.0.6 | MIT |
| class-variance-authority | 0.7.1 | Apache-2.0 |
| clsx | 2.1.1 | MIT |
| cookie | 1.1.1 | MIT |
| csstype | 3.2.4 | MIT |
| d3-array | 3.2.5 | ISC |
| d3-color | 3.1.1 | ISC |
| d3-ease | 3.0.2 | BSD-3-Clause |
| d3-format | 3.1.3 | ISC |
| d3-interpolate | 3.0.2 | ISC |
| d3-path | 3.1.1 | ISC |
| d3-scale | 4.0.3 | ISC |
| d3-shape | 3.2.1 | ISC |
| d3-time | 3.1.1 | ISC |
| d3-time-format | 4.1.1 | ISC |
| d3-timer | 3.0.2 | ISC |
| decimal.js-light | 2.5.1 | MIT |
| detect-libc | 2.1.2 | Apache-2.0 |
| enhanced-resolve | 5.27.0 | MIT |
| es-toolkit | 1.53.2 | MIT |
| eventemitter3 | 5.0.4 | MIT |
| fdir | 6.5.0 | MIT |
| graceful-fs | 4.2.12 | BlueOak-1.0.0 |
| immer | 11.2.13 | MIT |
| internmap | 2.0.3 | ISC |
| jiti | 2.7.0 | MIT |
| lightningcss | 1.33.0 | MPL-2.0 |
| lucide-react | 1.81.0 | ISC |
| magic-string | 1.4.5 | MIT |
| nanoid | 3.3.20 | MIT |
| picocolors | 1.1.1 | ISC |
| picomatch | 4.0.7 | MIT |
| postcss | 8.5.33 | MIT |
| react | 19.3.1 | MIT |
| react-dom | 19.3.1 | MIT |
| react-is | 19.3.1 | MIT |
| react-redux | 9.3.1 | MIT |
| react-router | 7.18.7 | MIT |
| react-router-dom | 7.18.7 | MIT |
| recharts | 3.11.1 | MIT |
| redux | 5.0.1 | MIT |
| redux-thunk | 3.1.0 | MIT |
| reselect | 5.2.0 | MIT |
| rolldown | 1.3.4 | MIT |
| scheduler | 0.28.0 | MIT |
| set-cookie-parser | 2.7.3 | MIT |
| source-map-js | 1.2.4 | BSD-3-Clause |
| tailwind-merge | 3.7.1 | MIT |
| tailwindcss | 4.3.5 | MIT |
| tapable | 2.3.4 | MIT |
| tiny-invariant | 1.3.3 | MIT |
| tinyglobby | 0.2.17 | MIT |
| undici-types | 8.9.0 | MIT |
| use-sync-external-store | 1.7.0 | MIT |
| victory-vendor | 37.4.1 | MIT AND ISC AND BSD-3-Clause |
| vite | 8.4.0 | MIT |

## npm — só ferramentas de build (não distribuídas)

| Pacote | Versão | Licença |
|---|---|---|
| @emnapi/core | 1.11.3 | MIT |
| @emnapi/runtime | 1.11.3 | MIT |
| @emnapi/wasi-threads | 1.2.3 | MIT |
| @napi-rs/wasm-runtime | 1.2.2 | MIT |
| @oxlint/binding-android-arm-eabi | 1.95.0 | MIT |
| @oxlint/binding-android-arm64 | 1.95.0 | MIT |
| @oxlint/binding-darwin-arm64 | 1.95.0 | MIT |
| @oxlint/binding-darwin-x64 | 1.95.0 | MIT |
| @oxlint/binding-freebsd-x64 | 1.95.0 | MIT |
| @oxlint/binding-linux-arm-gnueabihf | 1.95.0 | MIT |
| @oxlint/binding-linux-arm-musleabihf | 1.95.0 | MIT |
| @oxlint/binding-linux-arm64-gnu | 1.95.0 | MIT |
| @oxlint/binding-linux-arm64-musl | 1.95.0 | MIT |
| @oxlint/binding-linux-ppc64-gnu | 1.95.0 | MIT |
| @oxlint/binding-linux-riscv64-gnu | 1.95.0 | MIT |
| @oxlint/binding-linux-riscv64-musl | 1.95.0 | MIT |
| @oxlint/binding-linux-s390x-gnu | 1.95.0 | MIT |
| @oxlint/binding-linux-x64-gnu | 1.95.0 | MIT |
| @oxlint/binding-linux-x64-musl | 1.95.0 | MIT |
| @oxlint/binding-openharmony-arm64 | 1.95.0 | MIT |
| @oxlint/binding-win32-arm64-msvc | 1.95.0 | MIT |
| @oxlint/binding-win32-ia32-msvc | 1.95.0 | MIT |
| @oxlint/binding-win32-x64-msvc | 1.95.0 | MIT |
| @rolldown/binding-android-arm-eabi | 1.3.4 | MIT |
| @rolldown/binding-android-arm64 | 1.3.4 | MIT |
| @rolldown/binding-darwin-arm64 | 1.3.4 | MIT |
| @rolldown/binding-darwin-x64 | 1.3.4 | MIT |
| @rolldown/binding-freebsd-x64 | 1.3.4 | MIT |
| @rolldown/binding-linux-arm-gnueabihf | 1.3.4 | MIT |
| @rolldown/binding-linux-arm64-gnu | 1.3.4 | MIT |
| @rolldown/binding-linux-arm64-musl | 1.3.4 | MIT |
| @rolldown/binding-linux-ppc64-gnu | 1.3.4 | MIT |
| @rolldown/binding-linux-s390x-gnu | 1.3.4 | MIT |
| @rolldown/binding-linux-x64-gnu | 1.3.4 | MIT |
| @rolldown/binding-linux-x64-musl | 1.3.4 | MIT |
| @rolldown/binding-openharmony-arm64 | 1.3.4 | MIT |
| @rolldown/binding-wasm32-wasi | 1.3.4 | MIT |
| @rolldown/binding-win32-arm64-msvc | 1.3.4 | MIT |
| @rolldown/binding-win32-x64-msvc | 1.3.4 | MIT |
| @tailwindcss/oxide-android-arm64 | 4.3.5 | MIT |
| @tailwindcss/oxide-darwin-arm64 | 4.3.5 | MIT |
| @tailwindcss/oxide-darwin-x64 | 4.3.5 | MIT |
| @tailwindcss/oxide-freebsd-x64 | 4.3.5 | MIT |
| @tailwindcss/oxide-linux-arm-gnueabihf | 4.3.5 | MIT |
| @tailwindcss/oxide-linux-arm64-gnu | 4.3.5 | MIT |
| @tailwindcss/oxide-linux-arm64-musl | 4.3.5 | MIT |
| @tailwindcss/oxide-linux-x64-gnu | 4.3.5 | MIT |
| @tailwindcss/oxide-linux-x64-musl | 4.3.5 | MIT |
| @tailwindcss/oxide-wasm32-wasi | 4.3.5 | MIT |
| @tailwindcss/oxide-win32-arm64-msvc | 4.3.5 | MIT |
| @tailwindcss/oxide-win32-x64-msvc | 4.3.5 | MIT |
| @tybys/wasm-util | 0.10.3 | MIT |
| @typescript/typescript-aix-ppc64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-darwin-arm64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-darwin-x64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-freebsd-arm64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-freebsd-x64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-linux-arm | 7.0.2 | Apache-2.0 |
| @typescript/typescript-linux-arm64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-linux-loong64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-linux-mips64el | 7.0.2 | Apache-2.0 |
| @typescript/typescript-linux-ppc64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-linux-riscv64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-linux-s390x | 7.0.2 | Apache-2.0 |
| @typescript/typescript-linux-x64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-netbsd-arm64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-netbsd-x64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-openbsd-arm64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-openbsd-x64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-sunos-x64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-win32-arm64 | 7.0.2 | Apache-2.0 |
| @typescript/typescript-win32-x64 | 7.0.2 | Apache-2.0 |
| @vitejs/plugin-react | 6.3.0 | MIT |
| fsevents | 2.3.3 | MIT |
| lightningcss-android-arm64 | 1.33.0 | MPL-2.0 |
| lightningcss-darwin-arm64 | 1.33.0 | MPL-2.0 |
| lightningcss-darwin-x64 | 1.33.0 | MPL-2.0 |
| lightningcss-freebsd-x64 | 1.33.0 | MPL-2.0 |
| lightningcss-linux-arm-gnueabihf | 1.33.0 | MPL-2.0 |
| lightningcss-linux-arm64-gnu | 1.33.0 | MPL-2.0 |
| lightningcss-linux-arm64-musl | 1.33.0 | MPL-2.0 |
| lightningcss-linux-x64-gnu | 1.33.0 | MPL-2.0 |
| lightningcss-linux-x64-musl | 1.33.0 | MPL-2.0 |
| lightningcss-win32-arm64-msvc | 1.33.0 | MPL-2.0 |
| lightningcss-win32-x64-msvc | 1.33.0 | MPL-2.0 |
| napi-windows-process-start-time | 0.1.0 | MIT |
| oxlint | 1.95.0 | MIT |
| tslib | 2.8.1 | 0BSD |
| typescript | 7.0.2 | Apache-2.0 |
