

```mermaid
erDiagram
    USER ||--o{ EXPERIMENT : owns

    EXPERIMENT ||--|| SUBJECT : "has exactly one"
    EXPERIMENT ||--o{ MAZE_CONFIG : "has (usually 1, new one if camera moves)"
    EXPERIMENT ||--o{ TRIAL : "has N (days/repeats)"

    MAZE_CONFIG ||--o{ HOLE : "defines N holes"
    MAZE_CONFIG ||--o{ TRIAL : "reused by (same camera setup)"
    MAZE_CONFIG ||--o{ EXECUCAO : "pose training/evaluation/inference"
    TRIAL |o--o{ EXECUCAO : "optional except inference/processing; same maze_config"

    TRIAL ||--o{ TRIAL_RESULT : "one per processing execution (US-27)"
    EXECUCAO ||--o| TRIAL_RESULT : "produced (NOT NULL, same trial)"
    TRIAL ||--o{ EVENTO_BURACO : "has events"
    EXECUCAO ||--o{ EVENTO_BURACO : "detected (NOT NULL, same trial)"
    TRIAL ||--o{ CORRECAO_POSE : "manual pose fixes (US-10)"
    EXECUCAO ||--o{ CORRECAO_POSE : "review session (NOT NULL, same trial)"
    HOLE ||--o{ EVENTO_BURACO : "at"
    TRIAL_RESULT ||--o{ HOLE_VISIT : "ordered sequence of pokes"
    TRIAL ||--o{ RESULTADO_PROBE : "probe analysis, one per execution (US-26, phase=probe)"
    EXECUCAO ||--o| RESULTADO_PROBE : "produced (NOT NULL, same trial)"
    TRIAL ||--o{ RESULTADO_PROBE : "historical target source (treino_trial_id, acquisition)"
    HOLE ||--o{ HOLE_VISIT : "visited in (across trials sharing its config)"

    USER {
        int id PK
        string email
        string name
    }
    EXPERIMENT {
        int id PK
        int user_id FK
        string name
        string description
        int qts_trials
        string group_label "US-25: coluna group do trials.csv/probes.csv"
    }
    SUBJECT {
        int id PK
        int experiment_id FK, UK "1:1 — sem reuso entre experimentos"
        string name
        string genotype
        string notes
    }
    MAZE_CONFIG {
        int id PK
        int experiment_id FK
        string name "ex. 'setup padrão' vs 'câmera reposicionada dia 4'"
        float arena_diameter_cm
        int hole_count
        float hole_diameter_cm
        float px_per_10cm
        int threshold
        int min_area
        float center_x_px "float desde a 0005 (era int)"
        float center_y_px
        float platform_radius_px
        date calibration_date "US-02 RN02 — data da calibração da escala"
        float measured_error_pct "US-02 RN04 — erro medido, deve ser < 3%"
        string calibration_reference_video "US-02 — vídeo/quadro usados na calibração"
        int calibration_reference_frame "US-02"
        int calibration_width_px "US-02 — resolução de referência da calibração"
        int calibration_height_px "US-02"
        string calibration_segments "US-02 RN04 — JSON dos 2 segmentos usados, para scale verify recusar reuso"
    }
    HOLE {
        int id PK
        int maze_config_id FK
        int hole_number "0..N-1 ao redor da plataforma (US-04 RN02); 0 = buraco físico de referência (US-05)"
        float angle_deg "posição fixa, 0-360"
        float x_px "float desde a 0005 (era int)"
        float y_px
        float radius_px "US-04 RN06 — base das zonas de proximidade; ajustado na janela de maze create"
        bool is_target "alvo fixo para o subject durante toda a aquisição"
    }
    TRIAL {
        int id PK
        int experiment_id FK
        int maze_config_id FK
        string filename
        string filepath
        string status
        string phase "habituation|acquisition|probe"
        int day_number
        int trial_number_in_day
        float start_time_seconds "US-03 RN01/RN04 — início do intervalo útil (null = ainda não recortado)"
        float end_time_seconds "US-03 RN01/RN04 — fim do intervalo útil"
        bool interval_manually_adjusted "US-03 RN03/Cenário 2 — true se veio de ajuste manual, não da detecção automática"
        string content_hash "US-01 RN05 — sha256, detecta arquivo movido/alterado (US-27)"
        int width_px
        int height_px
        float fps_declared "US-01 RN01 — fps do cabeçalho do contêiner"
        float fps_real "US-01 RN02 — fps medido pelos carimbos de tempo dos quadros"
        bool fps_is_variable "US-01 RN03"
        int frame_count
        float duration_s
        datetime loaded_at "US-01 — quando a carga do vídeo foi feita"
        string trajectory_path "US-09/US-10 — data/interim/trial_<id>.parquet atual (contrato em docs/contrato-trajetoria.md)"
        float rotation_deg "US-05 RN01 — rotação da plataforma, 0-360, sem default (NULL = não registrada)"
        float cobertura_pose "US-10 RN03 — fração 0-1 dos quadros com os 3 pontos (contando interpolados e corrigidos); NULL sem série"
        int cobertura_execucao_id FK "US-27 — execução (do mesmo trial) que calculou a cobertura; seu metadata.qualidade_pose alimenta a VIEW qualidade_pose"
        bigint file_size_bytes "US-27 RN04 — checagem barata de arquivo alterado; NULL antes da 0007"
    }
    EXECUCAO {
        int id PK
        string kind "treino|avaliacao|inferencia|processamento (US-27)"
        string model_id "pesos locais em models/; obrigatório exceto em processamento sem pose"
        int maze_config_id FK "treino por montagem, nunca por trial"
        int trial_id FK "obrigatório na inferência e no processamento; nulo no treino"
        string status "concluido|falhou; nova tentativa = nova linha"
        float duration_seconds "finito e >=0; obrigatório na inferência concluída"
        string artifact_path "pesos, relatório, predições locais ou trajetória .parquet (processamento US-09)"
        json metadata "manifesto: dados, parâmetros, ambiente, máquina, commit, hashes e resultados"
        datetime recorded_at "instante do registro no banco (data da execução)"
        string git_commit "US-27 RN01 — HEAD do código executado; NULL sem git/legado"
        bool git_dirty "US-27 RN05 — alterações não commitadas; NULL = desconhecido"
        json limiares "US-27 RN01 — configs/default.yaml vigente"
        string limiares_sha256 "US-27 — hash dos bytes do arquivo de limiares"
        json parametros "US-27 RN01 — entradas e opções do processamento"
        string video_hash "US-27 RN04 — hash do vídeo verificado nesta execução"
        datetime iniciado_em "US-27 — início do processamento"
    }
    EVENTO_BURACO {
        int id PK
        int trial_id FK
        int hole_id FK
        int execucao_id FK "NOT NULL — FK composta (execucao_id, trial_id)"
        string tipo "descoberta|entrada"
        int quadro ">= 0"
        float t_s "segundos desde o início do intervalo útil (US-03 RN05)"
        float distancia_cm "US-11 — focinho→buraco, opcional"
        float angulo_deg "US-11 — cabeça→buraco, 0-360, opcional"
        json details "US-13 — confirmação, descoberta associada, hesitação, totais e inconsistências; {} no legado"
    }
    CORRECAO_POSE {
        int id PK
        int trial_id FK
        int execucao_id FK "NOT NULL — FK composta (execucao_id, trial_id); a sessão de pose review"
        int quadro ">= 0, índice no vídeo"
        string ponto "focinho|centro_corpo|base_cauda"
        float x_px "posição marcada à mão, px do quadro original, finita >= 0"
        float y_px
    }
    TRIAL_RESULT {
        int id PK
        int trial_id FK "não é mais UK desde a 0007: uma linha por execução"
        int execucao_id FK, UK "US-27 RN02 — NOT NULL; métrica órfã é erro de esquema"
        float distance_cm
        float speed_mean_cm
        float speed_max_cm
        float path_tortuosity
        float primary_latency_s "tempo até 1ª visita ao target"
        float total_latency_s "tempo até entrar na escape box (nulo na probe)"
        int primary_errors "buracos errados antes do 1º acerto"
        int total_errors "buracos errados no trial inteiro"
        string search_strategy "random|serial|spatial; US-20: gravado por barnes strategy classify, NULL = nao classificado"
        string heatmap_path
        string cox_test
        bool event_ocurred
        bool primary_event "US-22: true observado, false censurado, NULL nao avaliado"
        bool total_event "US-22: censura da entrada, independente da descoberta"
        float entropy_bits "US-22: coluna; US-20: gravada por barnes strategy classify, NULL quando indisponivel"
        datetime calculated_at "US-02 — quando as métricas foram calculadas"
        float px_per_10cm_used "US-02 RN05 — escala usada; obsoleta se != maze_configs.px_per_10cm"
        float route_efficiency "US-02 RN03 — caminho ideal / caminho percorrido"
        float interpolated_fraction "US-18 RN05 — fração interpolada das amostras usadas, 0..1"
    }
    RESULTADO_PROBE {
        int id PK
        int trial_id FK "o probe trial; gatilho exige trials.phase = probe"
        int execucao_id FK, UK "NOT NULL; FK composta (execucao_id, trial_id), como na 0007"
        int treino_trial_id FK "último acquisition do mesmo experimento antes do probe (RN06)"
        float alvo_angulo_deg_room "posição do alvo histórico na sala, 0..360"
        int alvo_buraco_platform "buraco do PROBE nessa posição"
        int primary_guess_buraco_platform "1ª entrada E (US-15); NULL = nada checado"
        float primary_guess_angulo_deg_room
        float primary_guess_t_s
        bool correct_guess "NULL só sem palpite"
        string regiao_tipo "quadrante"
        float regiao_largura_graus "probe.regiao_alvo_largura_graus"
        float tempo_regiao_s "centro_corpo no setor centrado no alvo"
        float tempo_observado_s "tempo com pose (região + fora)"
        int checagens_regiao
        int checagens_total
        datetime calculated_at
    }
    HOLE_VISIT {
        int id PK
        int trial_result_id FK
        int hole_id FK
        int visit_order "1,2,3... ordem cronológica no trial"
        float discovered_at_s "US-11 — descoberta (D), critério de percepção C1"
        float entered_at_s "US-13 — entrada (E), critério físico C2, tempo desde início do trial"
        float duration_s "quanto tempo o focinho ficou no buraco"
    }
```

`execucao` (migração `0006_pose_executions.sql`) registra o identificador do
modelo e o manifesto completo das tentativas de treino, avaliação e inferência
(US-07/US-08). Os binários dos pesos ficam em `models/`, fora do Git. O campo
`metadata` é JSONB e armazena versão/hash do conjunto, hiperparâmetros, ambiente,
máquina, commit do código, início/fim, hashes dos artefatos e resultados.
A FK composta `(trial_id, maze_config_id)` garante que a inferência use a montagem
do trial. Uma execução concluída de inferência exige duração e caminho de saída.
Registros não aceitam UPDATE: repetir ou corrigir uma execução acrescenta outra
linha com outro identificador. `metadata.run_id`, quando informado, é único por
tipo de execução: repetir o registro dos mesmos artefatos devolve o id anterior;
reutilizá-lo com outra proveniência é recusado. A exclusão segue a cadeia de
posse com CASCADE, como as demais tabelas.

## US-26 — análise do probe trial (migração `0015_us26_probe.sql`)

`resultado_probe` guarda o palpite (`primary_guess`, `correct_guess`) e a região-alvo
de um probe trial. É uma tabela própria porque o probe não tem as métricas de treino de
`trial_results` (RN05): latência, erros, eficiência e estratégia ficam vazias lá, e o
palpite não cabe em nenhuma coluna existente. Segue o padrão da 0007: uma linha por
trial, por execução, com `execucao_id NOT NULL` e FK composta `(execucao_id, trial_id)`;
"atual" é a linha mais recente (`db.probe.get_probe_result`).

- **Marca de probe:** é `trials.phase = 'probe'` (CHECK da 0001). Nenhuma coluna nova em
  `trials`. Um gatilho (`resultado_probe_confere_fases`) recusa resultado de probe para
  um trial que não é probe, e um alvo histórico que não venha de um trial `acquisition`
  do mesmo experimento.
- **Referencial da sala:** `alvo_angulo_deg_room` vem da montagem e da rotação do
  `treino_trial_id`, nunca da montagem do probe; `alvo_buraco_platform` é o buraco do
  probe que ocupa essa posição, com a rotação do probe.
- **Coerência do palpite** (`CHECK resultado_probe_palpite_coerente`): ou todos os
  campos `primary_guess_*` e `correct_guess` são NULL (nenhum buraco checado), ou
  nenhum é.
- O repositório (`db.probe`) não faz commit: `barnes probe analyze` e o job web
  `trial_metrics` gravam a execução e o resultado na mesma transação.

## US-27 — proveniência e catálogo (migração `0007_us27_proveniencia.sql`)

O escopo (`definicao-projeto.md`) lista as tabelas `animal`, `montagem`, `sessao`,
`trial`, `evento_buraco`, `metrica` e `execucao`. Os nomes já existentes foram
mantidos — renomear quebraria bancos já em uso — e a correspondência é:

| Escopo | Banco | Observação |
|---|---|---|
| `animal` | `subjects` | 1:1 com o experimento |
| `montagem` | `maze_configs` + `holes` | inclui a escala px→cm da US-02 |
| `sessao` | VIEW `sessao` | derivada de `trials` (animal, `day_number`, `phase`, data do 1º carregamento) |
| `trial` | `trials` | |
| `metrica` | `trial_results` | uma linha por trial, por execução |
| `evento_buraco` | `evento_buraco` | nova na 0007 |
| `execucao` | `execucao` | da 0006, estendida na 0007 |

- **Métrica órfã é erro de esquema (RN02).** `trial_results.execucao_id` e
  `evento_buraco.execucao_id` são `NOT NULL` com FK composta `(execucao_id, trial_id)`
  para `execucao (id, trial_id)`: a execução precisa existir e ser do mesmo trial.
- **Histórico.** Reprocessar acrescenta uma linha em `trial_results` (não há mais
  `UNIQUE(trial_id)`); o resultado "atual" é o mais recente. Resultados anteriores
  continuam ligados às execuções que os produziram.
- **`kind = 'processamento'`** registra limiares, parâmetros, commit, estado sujo,
  hash do vídeo e horário em colunas próprias. Na migração, cada métrica anterior
  à US-27 recebeu uma execução com `metadata.legado = true` (sem commit nem
  limiares), que nunca é tomada como reproduzível.
- **Cobertura de pose (US-10).** `trials.cobertura_pose` + `cobertura_execucao_id`,
  gravados por `pose series`/`pose review` (ver a seção da US-10 abaixo).
- `trials.status` (da 0001) não é usado: a situação no catálogo é derivada
  (ver `barnes.db.catalog`).

## US-10 — correções manuais e qualidade de pose (migração `0008_us10_correcao_pose.sql`)

- **`correcao_pose`**: um ponto marcado à mão por linha (quadro, ponto, x/y em pixels do
  vídeo original), sempre ligado à execução da sessão de revisão (`kind =
  'processamento'`, `parametros.comando = 'pose review'`) do **mesmo** trial, pela mesma
  FK composta de `trial_results`/`evento_buraco`. `UNIQUE(execucao_id, quadro, ponto)`.
  Imutável por trigger, como `execucao`: corrigir de novo é outra sessão, e ao aplicar
  vale a correção da execução mais recente. A execução de revisão é o registro da
  intervenção (RN05): trechos revisados (`parametros.trechos_revisados`), número de
  correções, commit e horário.
- **VIEW `qualidade_pose`** (`trial_id`, `cobertura_pose`, `cobertura_execucao_id`,
  `cobertura_minima`, `trechos_pendentes`, `qualidade`). A marcação de qualidade (RN06) é
  **derivada** da cobertura do trial e do relatório gravado na execução que a calculou
  (`execucao.metadata.qualidade_pose`): `revisao_pendente` se há trecho sinalizado não
  revisado, `insuficiente` se a cobertura ficou abaixo do mínimo vigente naquela
  execução, senão `suficiente`, e NULL sem cobertura. É a fonte única da marcação para
  o catálogo, `metrics executions`/`metrics process` e a exportação (US-25).

## US-13 — evidência da entrada (migração `0009_us13_entry_details.sql`)

`evento_buraco.details` é um objeto JSONB obrigatório, com `{}` como padrão
para descobertas da US-11, eventos legados e inserções sem detalhes. A entrada
continua usando `quadro` e `t_s` para seu instante; `details` preserva a evidência
complementar calculada pelo detector:

- `confirmed_at_s`: instante em que a duração mínima contínua foi confirmada.
- `discovery_quadro` e `discovery_t_s`: descoberta anterior associada, no mesmo
  trial e buraco.
- `delta_latency` e `delta_distance_cm`: hesitação D→E, em segundos e centímetros.
- `total_latency` e `total_distance_cm`: medidas até a entrada no alvo, quando
  aplicáveis, em segundos e centímetros.
- `issues`: inconsistências identificadas no processamento.

Os tempos usam a origem do intervalo útil (US-03). Uma entrada sem descoberta
anterior pode ser persistida para auditoria: medidas indisponíveis ficam `null`
e a inconsistência permanece em `issues`; ausência não é convertida em zero.
A aplicação valida JSON finito antes da escrita e o banco exige objeto JSON.
A FK de `execucao_id` e sua associação ao mesmo trial permanecem obrigatórias;
o chamador grava a execução e os eventos na mesma transação, sem commit interno.

## US-18 — distância e velocidade média (migração `0010_us18_deslocamento.sql`)

`barnes metrics displacement` grava uma linha em `trial_results` por execução, como os
demais processamentos. Ela reaproveita `distance_cm` e `speed_mean_cm` da 0001, que
passam a poder ser NULL quando não há pose válida, porque ausência não é zero.
`route_efficiency` fica NULL. A migração só acrescenta:

- `interpolated_fraction` (0..1, `CHECK`): fração das amostras usadas na distância que
  vieram de linhas `interpolado` da série (RN05). É NULL nas linhas antigas e nas do
  `metrics process` (US-02), que lê um CSV sem a marca de interpolação.

A ressalva de base temporal da velocidade (RN07) **não é coluna**: é derivada na
leitura de `trials.fps_is_variable` (`StoredTrialResult.speed_time_base_approx`), no
mesmo espírito de `is_stale` e da VIEW `qualidade_pose`. O comando recusa calcular se a
marca da série difere da do trial.

<!--
Pontos identificados na revisão do schema mas propositalmente adiados —
retomar quando os cards correspondentes forem abertos:

- US-19 (índice de eficiência de rota): resolvido pela US-02 — `path_tortuosity`
  fica para outra métrica; `route_efficiency` (caminho-ideal / caminho-real)
  é campo próprio, adicionado em `0002_us02_calibration.sql`.
- US-21 / US-29 (kappa entre classificação automática e observador humano):
  falta onde guardar o rótulo manual de estratégia para comparar contra o
  `search_strategy` automático.
-->

