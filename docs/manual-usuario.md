# Manual do usuário

**US-02: procedimento de calibração implementado. US-30: manual geral em rascunho.**

Manual de instalação e operação para o laboratório.

Treino, avaliação por região e inferência local (US-07/US-08) estão detalhados
no [guia de pose](pose-treino-avaliacao.md), incluindo instalação CUDA,
diagnóstico de hardware, fallback/D4, registro no banco e validação offline.

> **Critérios que este documento precisa fazer passar (US-30):**
> instalação concluída por **pessoa de fora** seguindo só este manual;
> operador processa um trial em **≤ 10 min**; funciona **offline**.
>
> Escrever pensando em quem nunca viu o projeto. Testar com alguém de fora
> **antes** do Sprint 5 — não durante.

## 1. Requisitos

| | |
|---|---|
| Sistema operacional | _D2_ |
| Python | 3.11 |
| GPU | Não obrigatória para inferência |
| Interface de calibração | Ambiente gráfico com teclado, mouse e OpenCV |
| Banco de dados | PostgreSQL instalado nativamente — ver seção 2.2.2 |

## 2. Instalação

### 2.1 Software

Na pasta do projeto, instale as dependências com Python 3.11 e `uv`:

```bash
uv sync
uv run barnes --help
```

Os exemplos abaixo usam `barnes` com o ambiente virtual ativado. Sem ativá-lo,
substitua por `uv run barnes`. No Windows PowerShell, uma alternativa sem `uv` é:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e . pytest ruff
.\.venv\Scripts\Activate.ps1
barnes --help
```

A instalação inicial exige acesso aos pacotes. Depois de instalados, a
calibração e o processamento descritos aqui funcionam sem acesso à internet,
desde que o Postgres do estudo (seção 2.2) já esteja acessível na rede local.
A janela exige `opencv-python` com suporte a interface gráfica; a variante
`opencv-python-headless` não atende esse fluxo.

### 2.2 Banco de dados

O projeto usa **um** PostgreSQL para tudo: montagens, escala (US-02), trials,
execuções, métricas e eventos. Antes do primeiro uso, e depois de cada
atualização do código, aplique as migrações:

```powershell
barnes db migrate
```

O comando só aplica o que ainda falta (registra o que já aplicou na tabela
`schema_migrations`); rodá-lo de novo não faz nada. O banco e o usuário
precisam existir, com permissão para criar tabelas.

**Conexão.** Copie `.env.example` para `.env` na pasta do projeto e ajuste
`BARNES_DATABASE_URL` (formato `postgresql://usuario:senha@host:porta/banco`).
O `.env` guarda a senha: **nunca o envie para o Git** (ele já está no
`.gitignore`). Também funcionam a opção `--dsn` de cada comando, que tem
precedência, ou a variável no terminal:

```powershell
$env:BARNES_DATABASE_URL = "postgresql://usuario:senha@localhost:5432/barnes"
```

#### 2.2.1 Banco local para desenvolvimento (Docker)

Para desenvolver sem o banco do laboratório, o repositório traz um Postgres
descartável em `docker-compose.yml` (exige Docker Desktop):

```powershell
Copy-Item .env.example .env   # uma vez
docker compose up -d          # sobe o Postgres na porta 5433
barnes db migrate             # banco de desenvolvimento
barnes db migrate --dsn postgresql://barnes:barnes@localhost:5433/barnes_test
```

Numa sessão seguinte, basta abrir o Docker Desktop e rodar `docker compose up -d`
— os dados ficam no volume. `docker compose down -v` apaga tudo. A porta é 5433
para não colidir com um PostgreSQL já instalado na 5432 (mude com
`BARNES_PG_PORT`). O banco `barnes_test` é só da suíte de testes.

#### 2.2.2 Banco da máquina do laboratório — PostgreSQL nativo (US-27, SCRUM-148)

> **Decisão (SCRUM-148): PostgreSQL instalado nativamente no Windows (opção A).**
> PostgreSQL é um servidor, não um arquivo (US-27 RN07): precisa estar instalado
> e rodando na máquina que guarda os dados. A instalação nativa é a via padrão,
> sobe sozinha com o Windows, funciona **offline** e tem licença permissiva
> (PostgreSQL License). No projeto, a máquina de referência é o PC onde o banco
> real já roda (o do Tiago) — é ele quem processa com os dados do estudo. Os
> demais integrantes desenvolvem com o banco local do Docker (seção 2.2.1), com
> as mesmas migrações.

**Instalação (uma vez, como administrador):**

1. Baixe o instalador oficial do PostgreSQL para Windows (EDB, versão 16 ou
   mais recente) e execute-o. Mantenha a porta **5432**, defina e **anote** a
   senha do superusuário `postgres`. O Stack Builder, oferecido no fim, não é
   necessário.
2. Crie o usuário e o banco do projeto, no PowerShell (troque a versão no
   caminho se for outra, e `SENHA` por uma senha sua):

   ```powershell
   & "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -c "CREATE ROLE barnes LOGIN PASSWORD 'SENHA';"
   & "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -c "CREATE DATABASE barnes OWNER barnes;"
   ```

3. Na pasta do projeto, copie `.env.example` para `.env` e ajuste a linha da
   conexão para o banco nativo:

   ```text
   BARNES_DATABASE_URL=postgresql://barnes:SENHA@localhost:5432/barnes
   ```

4. Crie as tabelas e confira:

   ```powershell
   barnes db migrate
   barnes catalog list     # "Nenhum trial catalogado." num banco novo
   ```

**A cada atualização do código** (antes de processar):

```powershell
git pull
uv sync
barnes db migrate        # aplica só as migrações novas; seguro repetir
```

`barnes db migrate` só funciona como esperado num banco criado por ele mesmo
(tabela `schema_migrations`). Um banco montado à mão precisa ser recriado pelos
passos acima.

**Alternativas avaliadas e não adotadas:**

| Opção | Por que não |
|---|---|
| B. Docker Desktop com `docker-compose.yml` | Exige virtualização (WSL2), reinício e o Docker aberto; a licença gratuita pode não cobrir uma instituição do porte do LNBio/CNPEM. Continua sendo o ambiente de **desenvolvimento** (seção 2.2.1). |
| C. Voltar para SQLite (plano B do escopo) | Exigiria reescrever as migrações (sem `JSONB`, `IDENTITY`, gatilhos PL/pgSQL, `DROP CONSTRAINT`) e a camada `src/barnes/db/`. Fica como contingência se a instalação nativa se mostrar inviável para o operador (US-27 RN07). |

## 3. Configurar uma montagem

Uma vez por arranjo de labirinto + câmera, não por trial. A geometria é
paramétrica (centro, raio, número de buracos e ângulo inicial — sem editor
de polígonos) e fica salva no banco (tabelas `maze_configs` e `holes`), não
em arquivo.

A escala px→cm (US-02) já pode ser calibrada (seções 3.3 a 3.6) e fica
gravada na própria montagem (`maze_configs`, mesma linha criada em 3.1).

O **buraco 0** de toda montagem é o **buraco físico de referência**
combinado com o laboratório (ver `docs/definicoes-metricas.md`, seção 6). É
ele que ancora o referencial da sala (US-05): posições comparadas entre
trials e entre dias são medidas a partir dele, não a partir da câmera.

### 3.1 Criar uma montagem

```
uv run barnes maze create \
  --experiment-id <id> --name "<nome da montagem>" \
  --reference-frame <video ou imagem de referência> \
  --arena-diameter-cm <cm> --hole-diameter-cm <cm>
```

Por padrão abre uma janela OpenCV sobre o quadro de referência, ajustável
**com o mouse e o teclado**, sem precisar informar centro/raio/N/ângulo/alvo
na linha de comando (eles têm um valor inicial razoável e são corrigidos na
janela):

- **Tecla `a`** detecta automaticamente o centro e o raio **da borda física
  da plataforma** no quadro (maior região clara contígua) e já reposiciona a
  marca amarela de centro — usar antes de arrastar poupa a parte mais difícil
  de "achar o meio a olho". Como os buracos costumam ficar recuados da borda
  (e mais ainda se a câmera não for perfeitamente zenital), o círculo que `a`
  posiciona é só um ponto de partida: ele não é o raio dos buracos.
- **Tecla `h`** detecta automaticamente o centro e o raio **da circunferência
  dos buracos** (é essa a medida que `--platform-radius-px` representa):
  procura as regiões escuras e aproximadamente circulares dentro da
  plataforma e ajusta um círculo aos centros encontrados. Precisa achar pelo
  menos 3 buracos plausíveis para funcionar — se sombra, reflexo ou o animal
  estiverem cobrindo buracos demais, a tecla não faz nada e o ajuste manual
  continua necessário.
- **Arraste o botão esquerdo** do centro (o detectado por `a`/`h`, ou
  qualquer ponto) até o **buraco físico de referência** — isso (re)define
  centro, raio **e** ângulo inicial de uma vez, calibrados contra um buraco de
  verdade (o ângulo vem da direção do arraste). Esse buraco vira o buraco 0
  e aparece com anel magenta, uma linha a partir do centro e o rótulo
  `ref`. **Confira que o `ref` caiu no buraco certo antes de confirmar:**
  arrastar até outro buraco desloca todos os ângulos de sala da montagem.
- **Clique com o botão direito** perto de um buraco já desenhado para
  marcá-lo como o buraco-alvo (fica vermelho).
- **`+` / `-`** aumentam/diminuem N (número de buracos) ao vivo, com teto de
  **30** (`+` não passa disso).
- **`[` / `]`** diminuem/aumentam o **raio do buraco** em meio pixel (o valor
  atual aparece no rodapé). Ajuste até o círculo desenhado cobrir o buraco
  real: as zonas de proximidade dos eventos e a região "buraco" da anotação
  de pose são medidas em múltiplos desse raio. `--hole-radius-px` só define
  o valor inicial; ele não sai de `--hole-diameter-cm`, porque a escala px→cm
  só é calibrada depois, sobre a montagem já criada.
- **`Enter`, `q` ou `Esc`** confirma e fecha a janela — mas antes de salvar, o
  sistema ainda corrige cada buraco individualmente para o buraco real mais
  próximo encontrado no quadro (dentro de duas vezes o raio do buraco
  ajustado), e informa quantos dos N foram corrigidos dessa forma. Os que não
  tiverem um buraco real próximo o bastante (sombra, animal, baixo contraste)
  ficam na posição estimada pelo círculo, como antes. Por isso os ângulos de
  cada buraco no `maze show` deixam de ser um passo perfeitamente uniforme de
  `360°/N` — é esperado, e é justamente o ponto: refletem a posição real, não
  mais só a aproximação teórica.

A marca amarela em cruz mostra onde está o centro atual, para conferir
visualmente se bate com o centro real da plataforma antes de confirmar.

As instruções também aparecem no rodapé da própria janela. Repita o arraste
quantas vezes quiser até os buracos desenhados coincidirem com os buracos
reais (Cenário 1) — cada novo arraste substitui centro/raio/ângulo
anteriores.

Se quiser informar os parâmetros manualmente em vez de usar o mouse (por
exemplo, reproduzindo uma montagem já medida), as opções `--center-x`,
`--center-y`, `--platform-radius-px`, `--hole-count`, `--start-angle-deg`,
`--target-hole-number` e `--hole-radius-px` continuam aceitas e só definem
o ponto de partida — a janela interativa ainda abre por cima. Use
`--no-interactive` para pular a janela e persistir direto os valores
informados (útil em script/teste); nesse caso `--center-x`, `--center-y` e
`--platform-radius-px` passam a ser obrigatórios.

Se algum parâmetro for inválido (N ≤ 2, raio não positivo, ou índice de
alvo fora de `0..N-1`), o comando recusa a gravação e informa qual
parâmetro falhou (com `--no-interactive`) ou simplesmente não atualiza o
desenho até um arraste válido ser feito (no modo interativo).

### 3.2 Reaproveitar uma montagem existente

```
uv run barnes maze show <id-da-montagem>
```

Lê a montagem do banco e imprime centro, raio, buracos e alvo — sem abrir
nenhuma janela. É o mesmo dado que outros comandos do pipeline vão
consultar para reaplicar a montagem a um novo trial, sem repetir a
configuração interativa.

Cada buraco é listado com dois ângulos: `[imagem]`, a posição no quadro do
vídeo, e `[sala]`, a posição fixa na sala contada a partir do buraco de
referência, marcado com `(REF)`.

### 3.3 A escala pertence à montagem

A escala px→cm é calibrada para a **montagem** criada na seção 3.1
(`--maze-config-id`, o mesmo id usado em `barnes maze show`). Use-a somente
com vídeos gravados na mesma posição, inclinação, zoom, enquadramento e
resolução de câmera da montagem — o programa não reconhece automaticamente
se a câmera se moveu entre gravações; essa identificação é responsabilidade
do operador.

Se a câmera mudou, crie uma **nova montagem** (`barnes maze create`) e
calibre-a separadamente; não reutilize o id de uma montagem com câmera
diferente. Vídeos com resolução diferente da referência usada na calibração
são recusados, para evitar aplicar uma escala de pixels incompatível. Para a
orientação da sala (rotação do referencial), veja a seção 3.7.

### 3.4 Calibrar com dois segmentos conhecidos

1. Escolha um vídeo em que os marcadores estejam visíveis e nítidos. Os dois
   comprimentos reais devem ser conhecidos em centímetros e estar no mesmo
   plano em que a trajetória será medida.
2. Escolha segmentos em direções diferentes, de preferência próximos de
   perpendiculares. Segmentos longos e bem definidos reduzem o efeito do erro
   de clique. Não use a terceira distância de verificação nesta etapa.
3. Execute, substituindo arquivo, id da montagem e comprimentos pelos seus dados:

   ```bash
   barnes scale calibrate --video data/raw/trial.mp4 --maze-config-id 1 --length-1-cm 20 --length-2-cm 20 --frame 0
   ```

   `--frame` é o índice do quadro, começando em zero; o padrão é o primeiro
   quadro. Se omitir os comprimentos, o programa os solicita no terminal. Use
   ponto como separador decimal, por exemplo `12.5`.
4. Na janela OpenCV, clique no início e no fim do primeiro segmento, depois no
   início e no fim do segundo. São quatro pontos, na ordem 1–2 e 3–4.
5. Revise as linhas e pressione **Enter**. O sistema calcula e grava uma nova
   versão da escala no banco e informa o fator em **cm/px**.

| Controle | Ação |
|---|---|
| Clique esquerdo | Adicionar a próxima extremidade |
| Clique direito ou Backspace | Desfazer o último ponto |
| R | Apagar todos os pontos e começar novamente |
| Enter | Confirmar quando todos os pontos estiverem marcados |
| Esc, X ou fechar a janela | Cancelar sem salvar a calibração |

O programa pode reduzir a imagem exibida para caber na janela; as coordenadas
retornadas são convertidas para os pixels do quadro original. O vídeo original
não é alterado.

Para cada segmento, o cálculo é `escala = comprimento_real_cm / comprimento_px`.
O fator salvo é a média aritmética das duas escalas. Por exemplo, 20 cm sobre
200 px e 15 cm sobre 150 px produzem `0.1 cm/px`.

Antes de salvar, o sistema verifica a consistência dos dois segmentos:

- Comprimentos reais e comprimentos em pixels devem ser positivos e finitos.
- A diferença relativa entre as duas escalas, `abs(s1 - s2) / média(s1, s2)`,
  deve ser estritamente menor que **3%**. Se falhar, confira os comprimentos,
  refaça os cliques e verifique a inclinação da câmera.
- Segmentos paralelos ou quase paralelos são recusados. A separação mínima de
  1° é uma proteção geométrica da implementação para exigir duas direções;
  não é um limiar biológico do estudo.

Essa verificação de consistência é distinta da verificação independente da
RN04. Um fator escalar não corrige perspectiva nem garante a mesma exatidão em
todos os pontos da imagem. Se a cena apresentar distorção, ajuste a câmera e
repita a calibração; não compense alterando os comprimentos reais informados.

### 3.5 Verificar a exatidão com uma terceira distância

Use outra distância real conhecida que **não participou da calibração**, no
mesmo plano da trajetória. Prefira outra posição e direção da cena para avaliar
o uso da escala fora dos dois segmentos originais.

```bash
barnes scale verify --video data/raw/trial.mp4 --maze-config-id 1 --length-cm 15 --frame 0
```

Marque apenas as duas extremidades dessa terceira distância e confirme com
Enter. O comando informa o comprimento medido em centímetros e o erro:

```text
erro (%) = 100 × abs(comprimento_medido - comprimento_real) / comprimento_real
```

O resultado é aprovado somente quando **erro < 3%**. Um erro de exatamente 3%
reprova; o comando retorna código de saída 1 quando a tolerância não é atendida.
Não reutilize um dos segmentos de calibração, mesmo invertendo suas
extremidades: o sistema rejeita essa repetição. Essa proteção não substitui a
escolha de uma referência fisicamente independente pelo pesquisador.

A verificação não substitui a escala salva; ela só grava o erro medido
(`measured_error_pct`, aprovado ou não) na própria montagem, para consulta em
`barnes scale show`. Se reprovar, revise a montagem e os marcadores, calibre
novamente e repita a medição independente antes de usar as métricas no
estudo. Uma recalibração zera essa verificação — refaça-a contra a escala
nova.

### 3.6 Consultar, reaproveitar e recalibrar

Consulte a escala atual da montagem:

```bash
barnes scale show --maze-config-id 1
```

Para processar outro vídeo com a mesma montagem, use o mesmo
`--maze-config-id`. A escala atual é aplicada automaticamente, sem marcar
novos pontos.

Para corrigir a calibração, execute novamente `barnes scale calibrate` com o
mesmo `--maze-config-id`. A operação **sobrescreve** a escala da montagem
(RN05) — não existe histórico de versões anteriores. Os resultados já
calculados (`barnes metrics process`) para trials dessa montagem ficam
**obsoletos**: o valor calculado com a escala anterior continua no banco,
mas `barnes metrics executions` passa a marcá-lo como tal.

Reprocesse os trials afetados para atualizar o resultado com a escala atual.
O sistema não recalcula nem apaga resultados antigos silenciosamente. Para
examinar o estado de um trial:

```bash
barnes metrics executions --trial 1
```

Esse comando apresenta o resultado, as métricas e se ficou obsoleto. Ao
comparar resultados entre trials, considere somente os que não estão
obsoletos. Se a câmera mudou fisicamente, crie uma **nova montagem**
(`barnes maze create`) em vez de recalibrar a mesma: os vídeos antigos ainda
pertencem à montagem em que foram gravados.

### 3.7 Câmera deslocada entre dias (US-05)

Se a câmera foi movida, girada ou reposicionada desde a montagem anterior,
**crie uma montagem nova** (seção 3.1) sobre um quadro do vídeo novo,
arrastando de novo até o **mesmo buraco físico de referência**. Os trials
gravados com a câmera nova usam a montagem nova (`--maze-config-id`).

Os ângulos de sala das duas montagens continuam comparáveis: eles são
contados a partir do buraco de referência, que não muda de lugar na sala,
e não a partir da posição da câmera.

A montagem nova também precisa da sua própria calibração de escala
(seções 3.3 a 3.5): a escala é da montagem, não do aparato.

## 4. Processar um trial

### 4.1 Processamento de métricas disponível na US-02

O processamento desta entrega recebe uma trajetória já extraída, em CSV. A
extração automática da trajetória a partir do vídeo pertence às outras
histórias do projeto e ainda precisa ser integrada. O CSV deve conter as
colunas `x_px`, `y_px` e `time_s`, com ao menos duas amostras, números finitos e
tempos não negativos e estritamente crescentes, em segundos **desde o início
do arquivo de vídeo** (a mesma referência do intervalo útil, seção 4.3). As
coordenadas devem ficar dentro do quadro e usar os pixels do vídeo original.
Amostras ausentes precisam ser tratadas antes de fornecer a trajetória.

Exemplo de `data/interim/trial.csv`:

```csv
x_px,y_px,time_s
10,20,0
40,60,1
70,100,2
```

```bash
barnes metrics process --video data/raw/trial.mp4 --trajectory data/interim/trial.csv --trial 1
```

`--trial` é o id do trial já carregado no banco (`barnes video load`); a
**montagem vem do próprio trial** — `--maze-config-id` é opcional e, se
informado, precisa ser a montagem do trial (a escala de outra montagem não
vale para ele, e o comando recusa). `--frame` (padrão 0) escolhe o quadro
usado para confirmar a resolução, igual a `scale calibrate`/`scale verify`;
o vídeo informado precisa ter a resolução do trial. O programa exige uma
escala válida para a montagem, verifica se a resolução do vídeo bate com a
da calibração, e calcula a distância percorrida em centímetros e a
velocidade média em cm/s.

**Só entram no cálculo as amostras dentro do intervalo útil do trial**
(US-03 RN02, seção 4.3): as de antes da soltura e as de depois do fim são
descartadas, e um trecho que cruza a fronteira não conta. O resultado
informa o intervalo usado (`interval_start_s`/`interval_end_s`) e quantas
amostras ficaram de fora (`samples_outside_interval`). Trial sem intervalo
registrado (carregado antes da US-03) é recusado — recarregue o vídeo.
Sem escala, o cálculo é bloqueado — antes mesmo de abrir o vídeo — com uma
mensagem solicitando a calibração daquela montagem. O resultado salvo
registra a escala exata usada (`px_per_10cm_used`), para detectar se fica
obsoleto numa recalibração futura.

**Conferência do vídeo e execução registrada (US-27).** Antes de calcular, o
vídeo informado em `--video` é comparado com o hash gravado no trial: se o
conteúdo for outro, o comando recusa (as métricas iriam para o trial errado).
Se o conteúdo for o mesmo mas o caminho mudou, processa e avisa. Cada
processamento grava uma linha em `execucao` — limiares de
`configs/default.yaml`, parâmetros, commit do código e se havia alterações
não commitadas — e as métricas apontam para ela. O resultado impresso traz o
`execucao_id`. Reprocessar não apaga o resultado anterior: cria outra execução
(seção 4.5).

A distância é a soma dos deslocamentos entre amostras. A velocidade média é
essa distância dividida pelo tempo entre a primeira e a última amostra. No CSV
acima, uma escala de `0.1 cm/px` resulta em 10 cm percorridos em 2 s, ou 5 cm/s.
Essas métricas não acrescentam interpolação, suavização ou detecção de eventos.

Opcionalmente, informe `--ideal-distance-px` com a distância ideal da rota,
medida no mesmo referencial de pixels. A eficiência é a razão entre a distância
ideal e a distância percorrida; embora seja adimensional, também exige escala
calibrada conforme a RN03. A distância ideal não pode exceder a percorrida. Se
ambas forem zero, a eficiência é indefinida e aparece como `null` no resultado.
A determinação automática dessa rota pertence à geometria e às demais
histórias do projeto.

### 4.2 Fluxo completo de vídeo

_A preencher nas demais histórias. O procedimento completo cronometrado do
critério de ≤ 10 min da US-30 ainda precisa de validação com um operador._

### 4.3 Recorte do intervalo útil (US-03)

Ao carregar um trial com `barnes video load`, o sistema sempre resolve um
**intervalo útil** — o trecho do vídeo entre a soltura do animal e o fim do
trial — antes de persistir. Nenhuma métrica, evento ou ponto de trajetória
calculado por estágios posteriores do pipeline usa quadros fora desse
intervalo (RN02) — hoje isso vale para `barnes metrics process` (seção 4.1),
que lê o intervalo gravado no trial e descarta as amostras de fora; e o
tempo zero de qualquer latência reportada é o início do intervalo, não o
início do arquivo de vídeo (RN05).

```
uv run barnes video load <video.mp4> \
  --experiment-id <id> --maze-config-id <id> \
  [--start-s <segundos> | --start-frame <quadro>] \
  [--end-s <segundos> | --end-frame <quadro>]
```

- **Sem nenhuma das opções acima** (fluxo principal, Cenário 1): o início é
  proposto automaticamente por uma heurística de movimento — compara cada
  quadro ao anterior e procura o primeiro trecho de movimento sustentado
  (remoção do cilindro ou o próprio animal se movendo), distinguindo isso
  do "parado" dos quadros iniciais. O fim é o fim do vídeo, já que este
  card não detecta automaticamente o momento da fuga (isso depende dos
  eventos por buraco de um card posterior). O intervalo proposto aparece
  no terminal antes de ser salvo — rodar o comando sem flags **é** a
  confirmação do valor proposto.
- **Com `--start-s`/`--start-frame` e/ou `--end-s`/`--end-frame`** (fluxo
  alternativo, Cenário 2): os valores informados substituem a proposta
  automática. O trial fica marcado como **"ajustado manualmente"**
  (coluna `interval_manually_adjusted`) — use quando a detecção automática
  errar o instante de soltura. Informe cada limite em segundos **ou** em
  número de quadro, nunca os dois para o mesmo limite.
- O comando recusa o recorte (sem salvar nada) se o fim não for maior que
  o início, ou se algum dos dois cair fora da duração do vídeo.
- Para salvar o trial, `--experiment-id` e `--maze-config-id` vão **juntos**:
  sem nenhum dos dois o vídeo só é inspecionado; com só um, o comando recusa
  em vez de deixar de salvar sem avisar. O mesmo vídeo (mesmo conteúdo,
  mesmo com outro nome de arquivo) não é carregado duas vezes — o comando
  explica, em vez de mostrar um erro de banco.

O intervalo efetivamente usado — início, fim e se foi ajuste manual — fica
gravado no registro do trial (`trials.start_time_seconds`,
`trials.end_time_seconds`, `trials.interval_manually_adjusted`) e pode ser
conferido depois, para auditoria (RN04).

> **Pendente:** a tarefa "validar a heurística nos 3 trials representativos
> de G1" depende de G1 ter acontecido (receber vídeos reais do LNBio — ver
> seção 2 da definição do projeto). A heurística acima é um ponto de
> partida genérico, calibrado só contra vídeo sintético; revisitar o limiar
> de movimento (`_MOTION_THRESHOLD_STD` em `src/barnes/io/trim.py`) assim
> que houver trials reais.

### 4.4 Rotação da plataforma (US-05)

Ao carregar o vídeo de um trial com `barnes video load`, a rotação da
plataforma é gravada junto. O padrão é `--rotation-deg 0`, porque o LNBio
não rotaciona a plataforma (resposta B4). Se o protocolo mudar, informe a
rotação real de cada trial:

```
uv run barnes video load <video.mp4> --experiment-id <id> \
  --maze-config-id <id> --rotation-deg 90
```

Trials carregados antes desse campo existir ficam **sem rotação** e são
recusados pelas análises que comparam trials. Para registrar ou corrigir a
rotação de um trial já carregado:

```
uv run barnes trial set-rotation <id-do-trial> <graus>
```

Para valores negativos, use `--` antes dos argumentos
(`barnes trial set-rotation -- 12 -90`).

Para conferir o buraco-alvo do trial nos dois referenciais:

```
uv run barnes trial show <id-do-trial>
```

```
Trial #12 (montagem #3)
Rotação da plataforma: 0°
Alvo [plataforma] target_hole_platform: buraco #3
Alvo [sala] target_angle_deg_room: 54.0°
```

Trials do mesmo animal devem mostrar o **mesmo** ângulo de sala para o
alvo, mesmo que tenham usado montagens diferentes (câmera deslocada) ou
rotações diferentes.

### 4.5 Catálogo de trials e proveniência (US-27)

```powershell
barnes catalog list                      # todos os trials; confere existência e tamanho do vídeo
barnes catalog list --verificar-hash     # relê cada vídeo e compara o conteúdo (lento)
barnes catalog list --procurar-em D:\videos_novos   # onde procurar vídeos movidos
barnes catalog list --json               # para outra ferramenta
```

O catálogo mostra trial, animal, sessão (o dia), fase, ordem no dia,
**situação** e **cobertura de pose**. A situação é calculada na hora:

| Situação | Significado |
|---|---|
| `sem_recorte` | sem intervalo útil (US-03); nada pode ser processado |
| `carregado` | pronto, ainda sem pose nem métricas |
| `pose_inferida` | há inferência de pose concluída, sem métricas |
| `trajetoria` | a série de pose foi gerada (`pose series`, seção 4.6), sem métricas |
| `processado` | métricas calculadas com a escala atual da montagem |
| `obsoleto` | métricas calculadas com uma escala que já foi trocada — reprocesse |

A **cobertura** de pose aparece depois do `barnes pose series` (seção 4.6), como `—`
antes disso. A coluna **qualidade** mostra `suficiente`, `revisão pendente` (há trechos
sinalizados ainda não revisados, seção 4.7) ou `INSUFICIENTE` (cobertura abaixo do
mínimo de `configs/default.yaml` mesmo depois da revisão). A mesma marcação vai no
`--json` (`qualidade_pose`) e nas métricas (`metrics process`, `metrics executions`).
A coluna **arquivo** mostra
`ok`/`presente` quando o vídeo confere; `movido`, `alterado` ou `ausente`
aparecem também como aviso no fim da listagem, com o id do trial. **Não
reprocesse um trial com vídeo divergente** antes de conferir o arquivo.

Para reproduzir um resultado antigo, pegue o `execucao_id` (em
`barnes metrics executions --trial N --history`) e consulte:

```powershell
barnes execution show 42
```

A saída traz o modelo de pose (se houve), os limiares, os parâmetros, o commit
e `reproduzivel`. Se `reproduzivel` for `false`, o código tinha alterações não
commitadas (ou não havia git) — o commit sozinho não reproduz aquele resultado.

### 4.6 Série de posição e orientação da cabeça (US-09, US-10)

Depois da inferência de pose do trial (`barnes pose infer`, US-07/08; ver o
[guia de pose](pose-treino-avaliacao.md)), gere a série que as próximas etapas
usam:

```powershell
barnes pose series --trial 12 --inference data\pose\inference\inferencia-<id>
```

`--inference` é o diretório que o `pose infer` imprimiu (com `execucao.json` e
`pose.csv`). O comando confere se a inferência é **do mesmo trial e do mesmo
vídeo** (hash), da mesma montagem e com o mesmo fps; exige a escala calibrada da
montagem (US-02) e grava **`data\interim\trial_12.parquet`** — um arquivo por trial,
sobrescrito ao reprocessar (o histórico fica nas execuções).

O arquivo tem **uma linha por quadro do intervalo útil**, com o focinho, o centro do
corpo e a base da cauda em **cm**, a orientação da cabeça **θ em graus** (0° = direita
da imagem, sentido horário na tela) e o tempo **t em segundos desde a soltura**. As
colunas e regras estão em [contrato-trajetoria.md](contrato-trajetoria.md).

- **Quadro sem pose não some nem é preenchido em silêncio**: a linha sempre existe.
  O comando trata as falhas de pose (US-10) com os parâmetros da seção `pose:` de
  `configs/default.yaml`:
  - **suaviza** cada ponto com mediana móvel (`suavizacao.janela_quadros`, padrão 5),
    o que remove um quadro isolado errado;
  - **interpola** lacunas **curtas**, de até `lacuna_curta_max_quadros` quadros (padrão
    5, 0,2 s a 25 fps) com o ponto presente antes e depois. Essas linhas ficam com
    `interpolado = true`;
  - **sinaliza para revisão** as lacunas **longas** e as que tocam o início ou o fim do
    intervalo útil. Essas ficam ausentes (`pose_valida = false`) até a revisão (seção 4.7).
- O terminal mostra a **cobertura de pose**: fração dos quadros com focinho, centro do
  corpo e base da cauda, contando interpolados e corrigidos. Mostra também a cobertura só
  da detecção, o mínimo (padrão 0,98) e a **qualidade**. Se houver trecho sinalizado, o
  comando avisa e indica `barnes pose review --trial 12`.
- **fps variável** (aviso da US-01): o comando avisa no terminal, e o aviso vai no
  arquivo (`fps_variavel`) e no catálogo (coluna **fps**). Os tempos desse trial são
  aproximados. Se houve interpolação, o relatório de qualidade leva essa ressalva (US-10 RN07).
- Cada geração registra uma execução (US-27) com o modelo usado e os parâmetros de
  tratamento; consulte com `barnes execution show <id>`. O caminho do arquivo e a
  cobertura ficam no catálogo.
- Rodar o comando de novo é seguro: a série é sempre refeita a partir do `pose.csv`, com
  as correções manuais já registradas, então nada é suavizado duas vezes nem perdido.

Requer o banco migrado até a `0008` (`barnes db migrate`).

### 4.7 Revisão dos trechos sinalizados (US-10)

```powershell
barnes pose review --trial 12
barnes pose review --trial 12 --video D:\videos\trial12.mp4   # vídeo em outro lugar
barnes pose review --trial 12 --todos     # inclui trechos já revisados antes
barnes pose review --trial 12 --margem 25 # mais quadros de contexto (padrão 10)
```

A janela abre **direto no primeiro trecho pendente** e só mostra os trechos
sinalizados, com alguns quadros de contexto. Não é preciso varrer o vídeo. O cabeçalho
mostra o trecho, os quadros, os pontos que faltam, o quadro atual e o ponto que o
próximo clique marca. Os pontos que a série já tem aparecem como círculos vazados, e
as marcações do operador como círculos cheios numerados.

| Tecla | Ação |
|---|---|
| `n` / `p` | próximo / anterior trecho |
| `d` / `a` | próximo / anterior quadro (dentro do trecho e da margem) |
| `1` / `2` / `3` | marcar focinho / centro do corpo / base da cauda |
| clique esquerdo | marca o ponto ativo no quadro |
| clique direito, Backspace | desfaz a última marcação |
| Enter | dá o trecho por revisado e vai ao próximo |
| `s` | salva e sai |
| Esc, `x`, fechar a janela | cancela sem gravar nada |

Não é preciso marcar todos os quadros de uma lacuna longa. Marque o ponto em quadros
espaçados de até 5 quadros: os vãos entre as marcações viram lacunas curtas e são
interpolados. Se o animal não aparece (por exemplo, dentro da caixa de fuga), dê o
trecho por revisado sem marcar nada. Ele deixa de ficar pendente, e a cobertura mostra
o que faltou.

Ao salvar, o comando grava, numa **execução própria** (US-27): as correções (tabela
`correcao_pose`), os trechos revisados, a nova série e a nova cobertura. Assim o número
final é auditável (`barnes execution show <id>`). Se a cobertura continuar abaixo do
mínimo, o trial fica marcado como **qualidade insuficiente** no catálogo e nas métricas.
O vídeo usado na revisão precisa ter o mesmo conteúdo (hash) do catalogado.

### 4.8 Distância total e velocidade média (US-18)

```powershell
barnes metrics displacement --trial 12
barnes metrics displacement --trial 12 --ponto focinho   # outro ponto do corpo
```

O comando lê **só a série** do trial (`data/interim/trial_<id>.parquet`, gerada por
`barnes pose series`), nunca o vídeo. Ele devolve **uma** distância total em cm e
**uma** velocidade média em cm/s por trial, sobre o intervalo útil. Antes de calcular,
confere se a série ainda corresponde ao trial: identidade, escala atual, fps,
intervalo e tempos. Se a montagem foi recalibrada depois da série, ou se o trial não
tem série, o comando recusa e pede para rodar `barnes pose series` de novo.

Como cada número é obtido:

- **Distância**: soma dos deslocamentos do centro do corpo entre quadros com o ponto.
  Um trecho sem o ponto é atravessado em linha reta, o que subestima um pouco e nunca
  inventa trajeto. O aviso diz quantos quadros foram atravessados.
- **Velocidade média**: distância ÷ tempo do **primeiro ao último quadro com o ponto**.
  Se falta pose no começo ou no fim do intervalo, esse tempo fica de fora, e o
  resultado mostra quanto (`edge_gap_s`) ao lado da duração do intervalo
  (`interval_duration_s`).
- **Fração interpolada** (`interpolated_fraction`): parte das amostras usadas que foi
  preenchida pela US-10. Basta um dos três pontos ter sido preenchido para o quadro
  contar, então o valor é conservador.
- **fps variável** (US-01): a distância sai normal; a velocidade sai com a ressalva de
  **base temporal aproximada**, impressa no terminal e marcada em
  `speed_time_base_approx`.
- Sem nenhum quadro com o ponto, distância e velocidade ficam **vazias**, nunca zero.

O resultado vai para `trial_results` numa execução própria (US-27). O JSON impresso traz
as métricas, os avisos, a cobertura e a qualidade de pose, e as colunas que a exportação
da US-25 vai usar:

| Coluna | Unidade | Conteúdo |
|---|---|---|
| `path_distance` | cm (metros na exportação da US-25) | distância total no intervalo útil (não é o `total_distance` do laboratório, que é S→E) |
| `mean_speed` | cm/s | velocidade média |
| `interpolated_fraction` | 0–1 | fração interpolada das amostras usadas |
| `speed_time_base_approx` | verdadeiro/falso | velocidade com base temporal aproximada (fps variável) |

As velocidades por fase do laboratório (`primary_speed`, `decision_speed`,
`total_speed`) não são calculadas aqui. O próprio `barnes_maze.py` as deriva das
distâncias e latências do `trials.csv`.

**Conferência contra a medida manual (aceite r ≥ 0,95).**

```powershell
barnes metrics distance-validate --manual referencia.csv
```

O CSV tem as colunas `trial_id,distance_cm_manual,observador,metodo,data`. O comando
pareia cada trial com o resultado atual de `metrics displacement`. Ficam de fora, com o
motivo, os trials sem resultado, com resultado obsoleto ou cujo resultado atual veio de
outro comando.

Cada rodada é gravada em `data/validation/distance/` (`correlacao.json` e
`correlacao.md`) com r, viés médio e erro relativo médio. O código de saída é 2 quando
r < 0,95. Sem `--manual`, a rodada é registrada como **bloqueada**.

Requer o banco migrado até a `0010` (`barnes db migrate`).

### Estratégia de busca contra o observador (US-21, aceite kappa ≥ 0,70)

Compara a estratégia que `barnes strategy classify` (US-20) atribuiu a cada trial com a
que um observador atribuiu à mão. O CSV de rótulos tem as colunas
`trial_id,estrategia_manual,observador,data`; `estrategia_manual` aceita `espacial`,
`serial` ou `aleatoria`, e também os nomes em inglês.

1. **Uma vez por anotação**, separe os trials em calibração e avaliação:

   ```powershell
   barnes strategy split --manual rotulos.csv
   ```

   A partição vai para `data/validation/strategy/particao.json` e nunca é
   sobrescrita. Se o CSV mudar, ela deixa de valer.

2. **Calibração**: compare só os trials de calibração.

   ```powershell
   barnes strategy agreement --subconjunto calibracao --manual rotulos.csv
   ```

   Se o kappa ficar abaixo de 0,70, o código de saída é 2. Para ajustar a regra: leia a
   matriz de confusão, mude a seção `estrategia` de `configs/default.yaml` (com a
   justificativa registrada em `docs/decisoes-sem-laboratorio.md` §10), rode
   `barnes strategy classify` de novo em **todos** os trials anotados e repita este
   passo.

3. **Avaliação final**: rode **uma vez**, depois que a calibração passar.

   ```powershell
   barnes strategy agreement --subconjunto avaliacao --manual rotulos.csv
   ```

   O relatório declara que esses trials não participaram do ajuste. Se a avaliação for
   repetida com limiares diferentes, a rodada sai com aviso de resultado otimista.

Cada rodada fica em `data/validation/strategy/agreement-<id>/` (`rodada.json` e
`rodada.md`), com o kappa, a matriz de confusão, a sensibilidade e a precisão por
categoria, os limiares usados e os trials deixados de fora, cada um com o motivo. Para
ver todas as rodadas em ordem: `barnes strategy agreement-history`. Sem `--manual`, a
rodada é registrada como **bloqueada**, que é a situação atual: não há rótulos de um
observador.

### 4.9 Similaridade de trajetórias (US-24, sob demanda)

Compara a **forma** das rotas de vários trials e devolve uma matriz de distâncias DTW,
em cm. Quanto menor a distância, mais parecidas as rotas. O cálculo só acontece quando
você pede, e nenhum outro comando nem o assistente web o executa. Precisa do extra
`longitudinal`, instalado **junto com os extras que a máquina já usa**:

```powershell
uv sync --extra anotacao --extra web --extra longitudinal
```

Um `uv sync` sem um extra desinstala esse extra. Sem o `longitudinal`, o comando
explica o que instalar.

```powershell
barnes longitudinal similarity --experiment-id 9 --fase acquisition
barnes longitudinal similarity --trials 12,15,21
```

Antes de comparar, cada trial precisa de:

1. série de pose (`barnes pose series`) com qualidade diferente de `insuficiente`;
2. rotação registrada (`barnes trial set-rotation`). Se faltar em **qualquer** trial,
   a rodada inteira é recusada, com a lista dos trials;
3. eventos de entrada (`barnes events enter`), porque a comparação vai da soltura até
   a **entrada no buraco-alvo**. Trial que não entrou no alvo até o tempo limite é
   comparado até o tempo limite e marcado como censurado.

As trajetórias vão para o referencial da sala e são reamostradas com 100 pontos ao
longo do caminho. O método, o número de pontos e a janela ficam na seção
`longitudinal` de `configs/default.yaml`.

Cada rodada cria `data/reports/similarity/similarity-<id>/` com:

- `matriz.csv`: a matriz, com os ids dos trials na primeira linha e na primeira coluna;
- `heatmap.png`: a mesma matriz como imagem;
- `manifesto.json`: parâmetros, trials comparados (animal, sessão, rotação, janela,
  censura, hash da trajetória), trials excluídos **com o motivo**, commit do código e
  tempo de cálculo.

Nada é gravado no banco. Se sobrar menos de 2 trials comparáveis, o comando para e
lista os motivos das exclusões.

### 4.10 Probe trial: palpite e tempo na região do alvo (US-26)

O probe trial é o trial carregado com `--phase probe` (`barnes video load`). A fase
fica gravada no trial e aparece no catálogo (`barnes catalog list`). No probe não há
alvo a alcançar, então **as métricas de treino não são calculadas**: latência, erros,
eficiência de rota, estratégia e entropia ficam vazias, no terminal, no banco e no
assistente web. Distância e velocidade (§4.8) continuam valendo.

A análise do probe:

```powershell
barnes probe analyze --trial 31
```

Antes, o probe precisa de série de pose (`barnes pose series`), rotação registrada e
eventos de entrada (`barnes events enter`). O animal também precisa ter ao menos um
trial de treino (`acquisition`) **antes** do probe: o alvo comparado é o do último
treino, na posição da sala, não o marcado na montagem do probe. Sem treino anterior, o
comando recusa.

O comando mostra:

- `primary_guess`: o primeiro buraco em que o animal **entrou** (o focinho dentro do
  buraco), com a posição na sala;
- `correct_guess`: se esse buraco está na posição do alvo treinado (`true`/`false`;
  vazio se o animal não entrou em nenhum buraco);
- `tempo_regiao_s` e `fracao_regiao`: tempo e fração do tempo com o centro do corpo no
  quadrante centrado no alvo treinado (90°; por acaso, seriam 25%);
- `checagens_regiao` / `checagens_total`: entradas em buracos do quadrante e no probe
  inteiro.

O resultado fica gravado no banco com a execução que o gerou, e o relatório completo vai
para `data/probe/probe-<id>/probe.json` (inclui o tempo em cada quadrante). A largura da
região fica em `configs/default.yaml`, seção `probe`. No assistente web, a tela de
resultados de um probe mostra esses números no lugar de latência e erros.

## 5. Saídas

Na US-02, os resultados são exibidos no terminal e persistidos no mesmo
Postgres do projeto. Use `barnes scale show`, `barnes metrics executions`,
`barnes catalog list` e `barnes execution show` para consultar os registros.
As exportações do produto completo abaixo permanecem previstas para suas
respectivas histórias:

| Arquivo | Conteúdo |
|---|---|
| `data/interim/trial_<id>.parquet` | série de pose por quadro: posição (cm), θ, t, `interpolado`, e o relatório de qualidade nos metadados (US-09/US-10, seções 4.6 e 4.7) |
| `data/validation/distance/distance-<id>/` | rodada de correlação da distância com a medida manual (US-18, seção 4.8) |
| `data/processed/trial_<id>.csv` | linha de `trials.csv`/`probes.csv` de um único trial (US-25) |
| `data/processed/trials.csv` / `data/processed/probes.csv` | consolidado de todos os trials de um experimento, no formato que o `barnes_maze.py` do laboratório lê sem alteração (US-25) |
| `data/processed/probes_complementar.csv` | palpite e região-alvo de cada probe (US-26, seções 4.10 e 5.1), fora do `probes.csv` |
| `data/probe/probe-<id>/probe.json` | relatório completo de uma análise de probe, com o tempo em cada quadrante (US-26) |
| Curvas e trajetória desenhada | ainda não implementado |

Todo trial com cobertura de pose calculada leva, nas saídas, a cobertura e a marcação de
qualidade (`suficiente`, `revisao_pendente`, `insuficiente`). Um trial de qualidade
insuficiente nunca aparece sem a marcação (US-10 RN06).

Colunas com posição trazem no nome o referencial em que estão expressas
(US-05 RN05): `_platform` para índice de buraco, `_room` para ângulo fixo
na sala e `_image` para ângulo no quadro do vídeo. Por exemplo,
`target_hole_platform` e `target_angle_deg_room`. Para comparar trials,
use sempre as colunas `_room`.

### 5.1 Exportação `trials.csv` / `probes.csv` (US-25)

```powershell
uv run barnes report set-group --experiment-id <id> --group WT
uv run barnes report trials --experiment-id <id> --out data/processed
uv run barnes report probes --experiment-id <id> --out data/processed
```

`report set-group` só precisa ser rodado uma vez por experimento (ou quando o
grupo mudar) — grava em `experiments.group_label`, que o `barnes_maze.py` lê
como `group`. `report trials` exporta os trials de habituação/aquisição;
`report probes`, os trials de fase `probe`.

Pré-requisitos de cada trial: a montagem calibrada (US-02, `barnes scale
calibrate`) e `barnes events enter` já ter sido rodado (US-13) — é de lá que
vêm a descoberta (D), a entrada (E) e a hesitação D→E. Sem isso, o trial entra
no CSV com as colunas numéricas em branco e aparece como pendência no
terminal (Cenário 3 do card: a coluna nunca falta, mas pode vir vazia).

**Esquema de `trials.csv`** — nomes, ordem e unidades exatamente como o
`barnes_maze.py` lê (`docs/decisoes-sem-laboratorio.md` §4; distâncias em
metros, o software calcula em cm internamente):

| Coluna | Unidade | Significado |
|---|---|---|
| `animal` | — | `subjects.name` do experimento |
| `group` | — | `experiments.group_label` (`report set-group`); `"WT"` vira `mutation = 0` no script, qualquer outro valor vira 1 |
| `day` | — | `trials.day_number` |
| `trial` | — | `trials.trial_number_in_day` |
| `primary_latency` | s | S→D: soltura até a descoberta do alvo (US-16) |
| `primary_distance` | m | distância percorrida de S a D |
| `primary_event` | 0/1 | 1 = descobriu dentro do tempo limite; 0 = censurado |
| `delta_latency` | s | D→E: hesitação entre descobrir e entrar (US-13) |
| `delta_distance` | m | distância percorrida de D a E |
| `total_latency` | s | S→E: soltura até a entrada no alvo (US-16) |
| `total_distance` | m | distância percorrida de S a E |
| `total_event` | 0/1 | 1 = entrou dentro do tempo limite; 0 = censurado |

Colunas complementares do projeto, sempre ao final (RN04 do card, nunca
inseridas entre as colunas acima): `execucao_id` (US-27 — qual execução de
`events enter` gerou a linha), `path_distance`/`mean_speed` (m e m/s, trial
inteiro, US-18), `interpolated_fraction`, `speed_time_base_approx` (ressalva
de fps variável), `pose_coverage`, `search_strategy`/`entropy_bits` (US-20 —
ausentes se o trial ainda não passou por `barnes strategy classify`) e
`primary_route_efficiency`/`total_route_efficiency` (US-19, S→D e S→E,
ausentes em trial censurado).

**Esquema de `probes.csv`** (B7, comportamento do probe ainda a confirmar
com o laboratório):

| Coluna | Unidade | Significado |
|---|---|---|
| `animal` / `group` | — | iguais ao `trials.csv` |
| `probe` | — | 0 = primeiro probe do experimento, 1 = segundo, ... (ordem por `day_number`/`trial_number_in_day`) |
| `primary_latency` | s | descoberta do antigo alvo; 90 s se não descobriu |
| `primary_distance` | m | distância até essa descoberta (ou até o fim do probe, se não descobriu) |
| `total_latency` | s | sempre 90 (duração fixa do probe) |
| `total_distance` | m | distância percorrida no probe inteiro |

As mesmas colunas complementares de `trials.csv` (acima) são exportadas
também em `probes.csv`. O script **não** lê `primary_event` de `probes.csv`:
ele calcula `primary_latency < total_latency` sozinho — por isso um probe
sem descoberta sai com `primary_latency == total_latency == 90`, nunca em
branco.

**Palpite do probe (US-26): `probes_complementar.csv`.** `barnes report probes` grava,
ao lado do `probes.csv`, o `probes_complementar.csv`, com uma linha por probe: chave
`animal`, `group`, `probe` (a mesma do `probes.csv`), o alvo histórico
(`target_angle_deg_room`, `target_hole_platform`, `treino_trial_id`), o palpite
(`primary_guess_hole_platform`, `primary_guess_angle_deg_room`, `correct_guess` como 0/1)
e a região-alvo (`time_target_region_s`, `target_region_fraction`,
`checks_target_region`, `checks_total`). Ele usa o resultado atual de
`barnes probe analyze` (§4.10); probe sem análise sai com a linha vazia e um aviso. O
palpite **não** entra no `probes.csv`: o script do laboratório não o lê, e o `primary_*`
de lá é a descoberta do alvo antigo, não a primeira entrada num buraco.

**Limitação conhecida (RN03 do card):** o critério de aceite formal — "o
`barnes_maze.py` carrega e processa o CSV gerado sem edição" — não pôde ser
verificado neste ambiente porque o script do laboratório não está disponível
aqui (vive fora deste repositório, na máquina do LNBio). O esquema de
colunas foi conferido linha a linha contra as citações de
`docs/decisoes-sem-laboratorio.md` §4, mas a execução real do script sobre a
saída automática continua pendente — quem tiver acesso ao script deve rodar
o Cenário 1 do card e registrar o resultado aqui.

### 5.2 Relatório de concordância humano-máquina (US-29)

Junta num documento só o resultado de todas as comparações com a anotação manual (pose,
descoberta, entrada, sequência, distância e estratégia), para anexar à ata de aceite:

```powershell
barnes report concordancia
```

Grava `docs/relatorio-concordancia.md` e `docs/relatorio-concordancia.json` (use
`--saida` para outro lugar e `--dados` se as rodadas não estiverem em `data/`). O comando
não compara nada: ele lê as rodadas que os comandos de validação já gravaram
(`barnes pose evaluate`, `events calibrate`, `events sequence --annotations`,
`metrics distance-validate`, `strategy agreement`). Gere o relatório de novo depois de
cada rodada.

Cada linha mostra o critério, o valor obtido, a diferença para o critério e o status:

- **aprovado**: a rodada mais recente foi uma comparação real e passou;
- **pendente (reprovado)**: houve comparação e ela não atingiu o critério;
- **bloqueado (sem referência)**: não há anotação manual ou nenhuma rodada foi feita.

O status geral só é aprovado quando todas as linhas estão aprovadas. Os trials comparados
com fps variável aparecem numa seção à parte. Hoje, sem anotação do laboratório, todas as
linhas estão bloqueadas.

## 6. Problemas comuns

| Situação | Procedimento |
|---|---|
| Montagem sem escala | Execute `barnes scale calibrate` com o mesmo `--maze-config-id` do processamento. |
| Escalas dos segmentos divergem | Confira unidades, cliques, plano dos marcadores e perspectiva; repita a calibração. |
| Segmentos têm a mesma direção | Escolha uma segunda referência em outra direção, preferencialmente perpendicular. |
| Erro independente ≥ 3% | Revise a montagem e calibre novamente antes de usar as métricas. |
| Resolução diferente da referência | Use os vídeos originais dessa montagem, ou crie outra montagem (`maze create`) e calibre-a. |
| Janela não abre | Execute em sessão gráfica com `opencv-python` e acesso ao monitor; a interface interativa exige janela. |
| Vídeo/quadro não pode ser lido | Confira caminho, formato e índice do quadro; o primeiro quadro é o 0. |
| Resultado parece ausente | Confira `--dsn`/`BARNES_DATABASE_URL` e o id do trial/da montagem. |
| Resultado marcado obsoleto | Reprocesse o trial (`metrics process`) para aplicar a escala atual; o resultado anterior continua no histórico. |
| "O vídeo informado não é o catalogado" | O arquivo em `--video` tem outro conteúdo. Ache o vídeo original (`barnes catalog list --verificar-hash --procurar-em PASTA`). |
| Catálogo mostra `movido`/`ausente` | O vídeo mudou de lugar. Informe o caminho novo em `--video` ao reprocessar; o caminho fica registrado na execução. |
| Execução marcada como suja | Havia alterações não commitadas no código. Faça commit e reprocesse para ter um resultado reproduzível. |

_Outros problemas serão acrescentados nas demais histórias, especialmente o
aviso de fps variável (US-01), que não é corrigido automaticamente._

## 7. API e verificação para desenvolvimento

O fluxo de descoberta, calibração contra D3 e entrada física (US-12/US-13)
está no [guia de calibração e entrada](eventos-calibracao-entrada.md). Ele inclui
a migração `0009`, os comandos `events enter`, `events calibrate` e
`events calibration-evidence`, o formato da entrega D3 e as saídas CSV/JSON.
Área/duração C2 e aceite G3 permanecem pendentes; sem anotação real não há
validação experimental. Consulte as [pendências por ticket](status-us12-us13.md).


### 7.1 Calibração sem janela

A coleta de cliques (`barnes.io.calibration_ui`), o cálculo
(`barnes.io.calibration`) e a persistência (`barnes.db.calibration`) são
módulos independentes. Um programa pode fornecer os pontos diretamente, sem
importar ou abrir a interface OpenCV:

```python
from barnes.db.calibration import save_calibration, require_calibration
from barnes.db.connection import get_connection
from barnes.io.calibration import Segment, calculate_calibration, verify_distance

result = calculate_calibration(
    [
        Segment((10, 10), (210, 10), 20),
        Segment((10, 30), (10, 230), 20),
    ]
)
print(result.cm_per_px)  # 0.1

with get_connection() as conn:  # usa BARNES_DATABASE_URL se omitido
    save_calibration(
        conn,
        maze_config_id=1,
        result=result,
        reference_video="data/raw/trial.mp4",
        reference_frame=0,
        reference_size=(640, 480),  # largura, altura do quadro original
    )
    calibration = require_calibration(conn, 1)

check = verify_distance(result, Segment((300, 100), (450, 100), 15))
print(check.accepted, check.relative_error)  # True, 0.0
```

Esse exemplo sobrescreve a escala da montagem (RN05) e tem os mesmos efeitos
de recalibração do CLI; use um `maze_config_id` e banco de testes ao
experimentar. `collect_segments(frame)`, em `barnes.io.calibration_ui`, cuida
exclusivamente da seleção interativa e retorna pares de pontos no
referencial original — não calcula nem persiste nada.

### 7.2 Testes

```bash
python -m pytest
python -m ruff check .
```

Os testes incluem imagem sintética com escala conhecida e uma terceira
distância independente, bloqueio sem escala, reutilização pela montagem e
obsolescência após recalibração. Os testes da janela simulam os eventos do
OpenCV; não substituem uma sessão manual com vídeo real. Os testes de
persistência (`tests/db/`, `tests/test_cli.py`) exigem
`BARNES_TEST_DATABASE_URL` (no `.env`) apontando para um Postgres **de teste**
com o schema aplicado (seção 2.2.1) — são pulados automaticamente sem ela. Os
testes nunca usam `BARNES_DATABASE_URL`, para não tocar no banco de trabalho.
