# barnes-maze

Quantificação do aprendizado espacial no labirinto de Barnes — extração
automática de trajetória, eventos por buraco e estratégia de busca a partir de
vídeo zenital de trial.

**Cliente:** LNBio · **Prazo:** 10 semanas, 5 sprints · **Equipe:** 5 integrantes

O software entrega os **dados**; a análise estatística de sobrevivência
permanece com o cliente, no `barnes_maze.py` que ele já domina. A ponte entre as
duas coisas é a exportação compatível com `trials.csv` e `probes.csv` (US-25).

A definição de escopo completa — cards, riscos, cronograma e critérios de aceite
— está em `definicao-projeto.md`, no diretório acima deste repositório.

> **Aviso para quem continuar a implementação (atualizado em 12/11/2026):**
> o laboratório nunca foi contatado, então G3 não fecha. Os limiares de
> `configs/default.yaml` são **decisões da equipe**, cada uma justificada em
> [`docs/decisoes-sem-laboratorio.md`](docs/decisoes-sem-laboratorio.md)
> (`versao_definicoes: decisoes-equipe-2026-11-12-sem-G3`); `encontrar` (3 cm/30°)
> continua provisório. Não há anotação manual, nem do laboratório nem pública:
> as comparações com anotação manual foram puladas (§5.1 do mesmo documento).
> Testes sintéticos não são aceite do laboratório.

## O que este projeto entrega

**US-22 — curvas por sessão:** `uv run barnes metrics learning-curves` gera
figuras por animal e grupo, com dispersão, censura e proveniência, somente a
partir do banco. Consulte o [guia e o contrato de integração](docs/curvas-aprendizado.md)
e aplique a migração `0011` antes de usar.

O que só ele pode entregar, e que a anotação manual não consegue produzir:

- **Eventos por buraco** — separar *encontrar* de *entrar*, com dwell e ordem de visitação
- **Orientação da cabeça** — para onde o animal olhava, não só por onde passou
- **Sequência completa de visitação** e classificação de estratégia
- **Exportação compatível** com o pipeline estatístico do laboratório

## Estrutura

```
barnes-maze/
├── configs/
│   ├── default.yaml              # limiares operacionais — decisões da equipe (sem G3)
│   ├── pose/single_animal.yaml   # perfil inicial de treino SLEAP-NN
│   └── montagens/README.md       # geometria persistida no PostgreSQL
├── src/barnes/
│   ├── io/                       # vídeo, escala px→cm, fps, recorte do trial
│   ├── pose/                     # inferência SLEAP, série x, y, θ, t
│   ├── geometry/                 # plataforma, buracos, rotação, referencial da sala
│   ├── events/                   # encontrar, entrar, dwell, ordem de visitação
│   ├── metrics/                  # latência, erros, distância, eficiência, entropia
│   ├── strategy/                 # classificador por regra e kappa contra o observador (US-21)
│   ├── longitudinal/             # curvas, DTW/Fréchet, probe, palpites
│   ├── stats/                    # qui-quadrado / Fisher sobre estratégias
│   ├── report/                   # CSV, PDF, gráficos
│   ├── db/                       # esquema PostgreSQL e acesso
│   └── cli.py
├── data/                         # NÃO versionado
│   ├── raw/                      # vídeos originais — somente leitura
│   ├── annotations/              # rótulos de pose
│   ├── interim/                  # trajetórias .parquet
│   └── processed/                # métricas e relatórios
├── models/                       # NÃO versionado — pesos do modelo de pose
├── notebooks/
├── tests/
│   └── fixtures/                 # trial de referência + resultado esperado
└── docs/
    ├── definicoes-metricas.md    # ← marco M1, aceite do cliente
    ├── protocolo-anotacao.md
    └── manual-usuario.md
```

### Quatro regras que fazem a estrutura valer alguma coisa

1. **`data/` e `models/` ficam fora do Git**, e `data/raw/` é somente leitura.
   Como estão no `.gitignore`, quem clona o repositório precisa **recriar essas
   pastas** — ver *Setup* abaixo.
2. **`notebooks/` é rascunho.** Nada que exista só ali conta como entregue.
3. **`configs/montagens/` é registro** de qual geometria produziu quais números.
   Versionado, sempre.
4. **`stats/` é separado de `longitudinal/`** porque os testes vão mudar depois
   da conversa com o estatístico.

E uma quinta, que vale por todas: **geometria e limiares são configuração, não
código.** Quando o laboratório revisar a definição de "encontrar" — e vai
revisar —, muda-se um número em `configs/` e reprocessa, sem tocar em visão
computacional.

## Instalação no laboratório (US-30)

No laboratório não se usa linha de comando nem Docker. Num PowerShell aberto na pasta
do projeto:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\instalar.ps1 -DatabaseUrl "postgresql://barnes:SENHA@localhost:5432/barnes"
powershell -ExecutionPolicy Bypass -File scripts\iniciar.ps1   # abre o assistente web no navegador
```

O instalador é idempotente e faz: uv + Python 3.11, `uv sync --locked` com todos os
extras de uma vez (`pose` só com GPU NVIDIA), `.env`, `barnes db migrate` no
PostgreSQL nativo, conferência da fila e do modelo (zip + SHA-256). O pacote de
entrega (sem PyInstaller) é este repositório num commit marcado + `uv.lock` + os
scripts + o build do front (`web/frontend/dist`) + o modelo em zip; a equipe o gera
com `scripts\empacotar.ps1`. Passo a passo para o operador em
[`docs/manual-usuario.md`](docs/manual-usuario.md); licenças em
[`docs/licencas.md`](docs/licencas.md).

## Setup (desenvolvimento)

Requer [uv](https://docs.astral.sh/uv/) e Python 3.11.

```bash
uv sync
mkdir -p data/raw data/annotations data/interim data/processed models
```

O `uv.lock` é gerado por `uv lock` e **deve ser versionado**: é ele que garante
que o modelo treinado na semana 4 ainda roda na semana 12.

Extras opcionais:

```bash
uv sync --extra pose          # SLEAP — ler o aviso no pyproject.toml antes
uv sync --extra anotacao      # leitor do .slp do SLEAP (sleap-io), sem CUDA (US-06)
uv sync --extra longitudinal  # DTW / Fréchet (US-24)
```

> **Cuidado: o `uv sync` remove os extras que não estão no comando.** Ele deixa o
> `.venv` exatamente igual ao pedido: `uv sync` sozinho desinstala `pose`,
> `anotacao` etc. que estavam instalados, e rodar os comandos acima um depois do
> outro deixa só o último. Junte todos os extras que você usa num único comando e
> repita sempre esse mesmo comando, inclusive depois de `git pull`:
>
> ```bash
> uv sync --extra anotacao                    # exemplo: quem só anota
> uv sync --extra anotacao --extra pose       # exemplo: máquina de GPU
> ```
>
> `uv run ...` não remove extras já instalados.

## Uso

Carregar um vídeo de trial e ver os metadados (US-01):

```bash
uv run barnes video load "data/OF_Animal_22_240919.mp4"
```

Mostra resolução, fps real medido (não o do cabeçalho do contêiner), duração,
número de quadros e o hash do arquivo, e abre uma janela navegável entre
quadros (`n`/`d` = próximo, `p`/`a` = anterior, `q`/Esc = fechar) — útil
porque o primeiro quadro pode estar obstruído.

Para também persistir o trial em `trials` (exige um `experiment` e um
`maze_config` já cadastrados):

```bash
uv run barnes video load "data/OF_Animal_22_240919.mp4" \
    --experiment-id 1 --maze-config-id 1 \
    --phase acquisition --day 1 --trial-in-day 1
```

Use `--no-preview` para rodar sem abrir janela (scripts, CI).

## Interface web (wizard + dashboard)

Ferramenta local de apresentação/operação (`web/backend` FastAPI + fila RQ,
`web/frontend` React/Vite). Fora dos 30 cards; chama as mesmas funções da CLI. A
fila usa o protocolo Redis, mas o servidor é o **Valkey** (BSD-3): o Redis 7.4+ não
tem licença permissiva, e o Garnet não funciona com o RQ (sem Redis Streams;
`scripts/testar_fila.py`, `docs/decisoes-sem-laboratorio.md` §20).

```powershell
uv sync --extra web --extra anotacao     # junte aqui todos os extras desta máquina
cd web/frontend; npm install; cd ../..
docker compose up -d --remove-orphans    # Postgres 5433 + Valkey 6380
# três terminais, a partir de barnes-maze/:
uv run --no-sync uvicorn web.backend.app.main:app --reload --port 8000   # aplica migrações
uv run --no-sync python -m web.backend.worker      # reinicie após mudar código: não recarrega
cd web/frontend; npm run dev                       # http://localhost:5173
```

Passos: vídeo e trial → buracos e escala → pose → resultados. A partir da pose, o
pipeline roda sozinho: série → eventos → **métricas consolidadas** (latência com
censura, erros, distância, eficiência, estratégia e entropia numa única execução,
que é o que as curvas da US-22 leem). Cada experimento precisa de um animal
cadastrado para entrar nas curvas.

**Sem Node (laboratório).** Com o front construído (`cd web/frontend; npm run build`,
feito por `scripts\empacotar.ps1`), a própria FastAPI serve `web/frontend/dist` em
`http://127.0.0.1:8000/`, com fallback de SPA para as rotas do React; `/api` não é
afetado (`web/backend/app/frontend.py`). `scripts\iniciar.ps1` sobe o servidor e o
worker e abre o navegador.

**Saúde e Dashboard.** `GET /api/health` mostra banco (com migrações pendentes), fila e
workers vivos, sem expor senha; o front exibe uma faixa quando algo está fora. O
Dashboard edita o grupo do experimento, exporta `trials.csv`/`probes.csv`/
`probes_complementar.csv` (um link por arquivo), calcula a similaridade (US-24, sob
demanda, job `similarity`, migração `0016`) e gera a concordância (US-29, em
`data/reports/concordancia/`). O download só serve `data/processed` e `data/reports`.

**Modo demonstração.** Sem modelo de pose treinado, o passo de pose oferece
"Rodar demonstração": uma trajetória **sintética** (regra fixa, em
`web/backend/app/demo_pose.py`) passa pela inferência e por todo o pipeline real.
O `model_id` `DEMO-SINTETICO-m<montagem>` fica na proveniência e a tela mostra a
faixa DEMO. Serve para mostrar o software; não é dado experimental nem aceite.

## Banco de dados

O schema (Postgres puro, sem ORM) mora em `database/migrations/`, gerado a
partir de `docs/DER.md`.

Para desenvolvimento local, suba um Postgres descartável com Docker Compose:

```bash
cp .env.example .env      # uma vez — o .env não é commitado
docker compose up -d      # Postgres na porta 5433 (não colide com um nativo na 5432)
uv run barnes db migrate
uv run barnes db migrate --dsn postgresql://barnes:barnes@localhost:5433/barnes_test
```

(Contra o Postgres real do laboratório, troque só o `BARNES_DATABASE_URL` no
`.env`.) O banco `barnes_test` é só da suíte de testes
(`BARNES_TEST_DATABASE_URL`); os testes nunca tocam o banco de trabalho. Numa
próxima sessão: abra o Docker Desktop e rode `docker compose up -d`. A
máquina do laboratório usa PostgreSQL instalado nativamente (decisão da
SCRUM-148) — passo a passo em `docs/manual-usuario.md` §2.2.2.

Migrações são arquivos `.sql` numerados (`0001_...`, `0002_...`), aplicados em
ordem e registrados em `schema_migrations` — rodar o comando de novo não
reaplica o que já foi feito. Alterações de schema viram um novo arquivo
`NNNN_descricao.sql`, nunca uma edição do anterior.

O acesso ao banco em `src/barnes/db/` usa `psycopg` diretamente (sem ORM):
schema explícito em SQL, consistente com a regra de que geometria e limiares
são configuração, não abstração escondida em código.

## Calibração px → cm (US-02)

A calibração usa dois segmentos conhecidos, marcados em uma janela OpenCV, e
salva a escala direto na montagem (`maze_configs`, no mesmo Postgres do
resto do projeto — sem banco separado). Use `--maze-config-id` com o id de
uma montagem já criada por `barnes maze create`.

```bash
uv run barnes scale calibrate --video data/raw/trial.mp4 --maze-config-id 1 --length-1-cm 20 --length-2-cm 20
uv run barnes scale verify --video data/raw/trial.mp4 --maze-config-id 1 --length-cm 15
uv run barnes scale show --maze-config-id 1
```

Clique nas quatro extremidades em ordem, dois pontos por segmento, e confirme
com Enter. Para verificar a exatidão, marque uma terceira distância independente;
o erro aceito é estritamente menor que 3%. Uma recalibração sobrescreve a
escala da montagem (RN05) e invalida os resultados calculados com a escala
anterior — eles ficam no banco, mas marcados como obsoletos até reprocessar.

O processamento disponível recebe uma trajetória existente em CSV com as
colunas `x_px,y_px,time_s` (`time_s` desde o início do vídeo). A montagem e o
intervalo útil (US-03) vêm do próprio trial, e só as amostras dentro do
intervalo entram nas métricas. A inferência automática de trajetória a partir
do vídeo permanece nas demais histórias do projeto.

```bash
uv run barnes metrics process --video data/raw/trial.mp4 --trajectory data/interim/trial.csv --trial 1
uv run barnes metrics executions --trial 1 [--history]
```

## Proveniência e catálogo (US-27)

Cada `metrics process` grava uma linha em `execucao` com limiares
(`configs/default.yaml`), parâmetros, commit e se havia alterações não
commitadas, e as métricas apontam para ela — métrica sem execução é recusada
pelo próprio banco. O vídeo é conferido pelo hash antes do cálculo.

```bash
uv run barnes execution show 42          # tudo o que a execução 42 usou
uv run barnes catalog list               # trial, animal, sessão, situação, cobertura, arquivo
uv run barnes catalog list --verificar-hash --procurar-em D:/videos   # vídeos movidos/alterados
```

Sem escala para a montagem, o cálculo é bloqueado. O procedimento completo,
os controles da janela, a API sem interface gráfica e a recalibração estão no
[manual do usuário](docs/manual-usuario.md).

## Anotação de pose (US-06)

Prepara o conjunto de treino do modelo de pose: escolhe quadros com o animal
no centro, na borda e perto dos buracos, converte as anotações feitas no
SLEAP, divide em treino/validação/teste **por trial** e verifica que nenhum
trial vazou entre conjuntos.

```bash
uv run barnes pose sample --video data/raw/trial.mp4 --maze-config-id 1   # exporta PNGs
# ... anotar no SLEAP (focinho, centro_corpo, base_cauda) ...
uv run barnes pose import-slp data/annotations/projeto.slp
uv run barnes pose split
uv run barnes pose check-split
uv run barnes pose report   # montagem de cada trial, registrada pelo sample
```

Parâmetros do protocolo na seção `anotacao` de `configs/default.yaml`; passo a
passo completo em [docs/protocolo-anotacao.md](docs/protocolo-anotacao.md).

Para verificar a implementação:

```bash
uv run python -m pytest
uv run python -m ruff check .
```

## Treino, avaliação e inferência de pose (US-07/US-08)

SLEAP-NN 0.3.1 / PyTorch, versões fixadas em `pyproject.toml` e `uv.lock`.
O fluxo prepara pacotes de quadros rotulados por montagem, treina e versiona
pesos em `models/`, avalia erro global e por região e executa inferência local
por trial. Hiperparâmetros, dados, ambiente, máquina e tempos ficam nos
manifestos e na tabela `execucao` (migração `0006`).

```powershell
uv run --no-sync barnes pose hardware --out data/pose/hardware.json
uv run --no-sync barnes pose prepare-training --maze-config-id 1
uv run --no-sync barnes pose train --dataset data/pose/datasets/dataset-<id>
uv run --no-sync barnes pose evaluate --model models/<id> --dataset data/pose/datasets/dataset-<id>
uv run --no-sync barnes pose infer --model models/<id> --trial 1
```

Instalação CUDA, fallback/D4, parâmetros, recuperação e aceite offline estão
em [Treino e avaliação de pose](docs/pose-treino-avaliacao.md). Os caminhos
`<id>` são preenchidos com as saídas reais dos comandos. Treino requer dados
anotados e NVIDIA elegível; a implementação não inclui pesos treinados do
laboratório.

A pose bruta (`pose.csv`, em pixels) vira a **série de trajetória** da US-09 —
uma linha por quadro do intervalo útil, posição em cm, orientação da cabeça θ em
graus e t desde a soltura —, gravada em `data/interim/trial_<id>.parquet` sob o
contrato de [`docs/contrato-trajetoria.md`](docs/contrato-trajetoria.md):

```powershell
uv run barnes pose series --trial 1 --inference data/pose/inference/inferencia-<id>
```

O mesmo comando trata as falhas de pose (US-10). Suaviza os pontos, interpola as
lacunas curtas (marcadas `interpolado`) e sinaliza as longas, com os limites da seção
`pose:` de `configs/default.yaml`. Também grava a cobertura de pose do trial. Os
trechos sinalizados são revisados numa janela que abre direto neles, e as correções
ficam registradas numa execução:

```powershell
uv run barnes pose review --trial 1
```

## Calibração de eventos e entrada física (US-12/US-13)

Para detecção de entrada (E), hesitação D→E e calibração contra anotação manual
(US-12/US-13), use os novos comandos:

```powershell
uv run barnes db migrate
uv run barnes events enter --trial 1 --config configs/default.yaml
uv run barnes events calibrate --trial 1 --kind descoberta --annotations data/annotations/d3.json
uv run barnes events calibrate --trial 1 --kind entrada --annotations data/annotations/d3.json
uv run barnes events calibration-evidence data/calibration/events/<uuid>.json
```

Substitua os IDs/caminhos pelos dados reais. A área e a duração de entrada são
decisões da equipe (raio ×1,0 e 0,2 s); sem anotação manual (D3), a calibração
registra bloqueio.
Veja o [guia de operação](docs/eventos-calibracao-entrada.md) e o
[status por subtask](docs/status-us12-us13.md). A validação experimental e o
aceite do laboratório continuam pendentes.

## Trial de referência e teste de regressão (US-28)

`tests/fixtures/trial_referencia.mp4` é um vídeo curto e sintético (96
quadros, 200x150px, 20fps), versionado em Git, que exercita o carregamento
de vídeo e o recorte do intervalo útil (US-01/US-03) de ponta a ponta.
`tests/fixtures/trial_referencia_esperado.yaml` registra a geometria, os
limiares e os valores esperados de todas as métricas do pipeline para esse
vídeo. `tests/test_us28_trial_referencia.py` roda o pipeline sobre o fixture
e falha se qualquer métrica sair da tolerância declarada, identificando qual
métrica e por quanto:

```powershell
uv run pytest tests/test_us28_trial_referencia.py -v
```

Sem modelo de pose treinado no repositório (`models/` é gitignorado), a
trajetória não vem de inferência real: é injetada diretamente como
`PoseFrames` sintético, com a mesma função de trajeto usada para desenhar o
vídeo (`_scenario_path`), e passada por `barnes.pose.series.build_series`
para entrar no contrato oficial da trajetória. O vídeo exercita US-01/US-03
de verdade; os estágios de pose em diante usam essa trajetória conhecida de
antemão, não o conteúdo de pixel do vídeo.

Os limiares usados (`encontrar`, `entrar`, `erro`, `trial`) são fixados no
próprio YAML do fixture, não lidos de `configs/default.yaml`, para que o teste
proteja o **cálculo** e não a configuração. Hoje eles coincidem com as decisões
da equipe (`docs/decisoes-sem-laboratorio.md`), exceto o tempo limite: 10 s,
porque o vídeo do fixture tem menos de 5 s (produção usa 180 s).

**Atualizar os valores esperados exige justificativa no commit.** Ajustar o
esperado só para fazer o teste passar depois de uma mudança é exatamente o
que este teste existe para impedir. Uma atualização legítima (ex.: mudança
de definição acordada em G3, correção de um bug no cálculo anterior) precisa
dizer, na mensagem do commit, qual métrica mudou, por quê, e qual decisão ou
issue motivou a mudança.

Este teste **passa antes de qualquer merge na branch principal** — é a
defesa do projeto contra regressão silenciosa com cinco pessoas mexendo em
módulos interdependentes. Hoje isso é uma regra de processo (revisão de PR),
não uma verificação automática de CI; não há `.github/workflows` configurado
neste repositório ainda.

Cobertura atual: pose, descoberta (D), entrada (E) e dwell, sequência de
visitação, erros, latência/distância com censura (S→D e S→E), distância
percorrida, velocidade média e eficiência de rota pela rota da US-02 (CSV em
px), e distância/velocidade média/fração interpolada pela rota da US-18 (série
do contrato, `compute_displacement`), conferindo que as duas rotas concordam.
**Não coberto** (ainda não implementado no pipeline): classificação de
estratégia/entropia (US-20), kappa contra observador (US-21), DTW/Fréchet e
demais análises longitudinais. **Não exercitado pelo fixture**: lacunas de pose
(a fração interpolada é 0), trial censurado (o animal entra no alvo antes do
tempo limite) e fps variável — esses casos ficam nos testes unitários de cada
módulo.

## Antes de escrever código

Dois avisos que valem mais que qualquer linha deste repositório:

**Não mude os limiares de `configs/default.yaml` por conta própria.** Sem
contato com o laboratório, cada valor é uma decisão da equipe registrada em
`docs/decisoes-sem-laboratorio.md`; o `dwell` continua `null` de propósito.
Mudar um limiar exige atualizar esse documento junto com o YAML. Valores
escolhidos por conveniência produzem números plausíveis e bem formatados, sem
relação com o que o laboratório chama de latência. Ver
`docs/definicoes-metricas.md`.

**Confira a licença de todo pacote antes de adotar.** US-30 exige nenhuma
dependência GPL/AGPL na distribuição; as principais são BSD/MIT/Apache-2.0, com
exceções **declaradas** em [`docs/licencas.md`](docs/licencas.md) (psycopg LGPL-3.0,
usado sem modificação; MPL-2.0 de `tqdm`/`certifi`). Gere de novo a auditoria com
`uv run --no-sync python scripts/auditar_licencas.py` depois de mudar o `uv.lock`. Por isso `scipy` + `scikit-learn` em vez
de `pingouin` (GPL-3), e por isso adotar YOLO-pose (AGPL) seria decisão do
cliente, não da equipe. Com desenvolvimento assistido por IA, a chance de uma
sugestão GPL entrar sem revisão aumenta.
