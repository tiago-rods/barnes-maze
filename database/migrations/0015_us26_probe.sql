-- US-26: resultado da análise do probe trial (primary_guess, correct_guess e região-alvo).
--
-- Tabela própria, separada de trial_results: o probe não tem métricas de treino ao
-- alvo (RN05), e misturar as duas coisas na mesma linha deixaria colunas de treino
-- vazias "por convenção". Como trial_results desde a 0007, é uma linha por trial, por
-- execução: reprocessar acrescenta, e "atual" é a linha mais recente.
--
-- Tudo no referencial da sala (US-05): o alvo histórico é a posição na sala do alvo do
-- último trial de treino (acquisition) do mesmo experimento, lida da montagem e da
-- rotação DESSE trial (RN06), e treino_trial_id registra de qual trial ela veio.

BEGIN;

CREATE TABLE resultado_probe (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    trial_id INTEGER NOT NULL REFERENCES trials (id) ON DELETE CASCADE,
    execucao_id INTEGER NOT NULL,
    -- Origem do alvo histórico (RN06).
    treino_trial_id INTEGER NOT NULL REFERENCES trials (id) ON DELETE CASCADE,
    alvo_angulo_deg_room DOUBLE PRECISION NOT NULL
        CHECK (alvo_angulo_deg_room >= 0 AND alvo_angulo_deg_room < 360),
    -- Buraco do PROBE que ocupa a posição do alvo histórico (índice da montagem do probe).
    alvo_buraco_platform INTEGER NOT NULL CHECK (alvo_buraco_platform >= 0),
    -- Primeiro buraco checado (entrada E, US-15). NULL = nenhum buraco checado.
    primary_guess_buraco_platform INTEGER CHECK (primary_guess_buraco_platform >= 0),
    primary_guess_angulo_deg_room DOUBLE PRECISION
        CHECK (primary_guess_angulo_deg_room >= 0 AND primary_guess_angulo_deg_room < 360),
    primary_guess_t_s DOUBLE PRECISION CHECK (primary_guess_t_s >= 0),
    -- NULL só quando não há palpite: sem checagem não é acerto nem erro.
    correct_guess BOOLEAN,
    -- Região-alvo (RN04): setor centrado no alvo histórico.
    regiao_tipo TEXT NOT NULL CHECK (regiao_tipo IN ('quadrante')),
    regiao_largura_graus DOUBLE PRECISION NOT NULL
        CHECK (regiao_largura_graus > 0 AND regiao_largura_graus <= 360),
    tempo_regiao_s DOUBLE PRECISION NOT NULL
        CHECK (tempo_regiao_s >= 0 AND tempo_regiao_s < 'Infinity'::DOUBLE PRECISION),
    tempo_observado_s DOUBLE PRECISION NOT NULL
        CHECK (tempo_observado_s >= tempo_regiao_s
               AND tempo_observado_s < 'Infinity'::DOUBLE PRECISION),
    checagens_regiao INTEGER NOT NULL CHECK (checagens_regiao >= 0),
    checagens_total INTEGER NOT NULL CHECK (checagens_total >= checagens_regiao),
    calculated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT resultado_probe_execucao_fk
        FOREIGN KEY (execucao_id, trial_id)
        REFERENCES execucao (id, trial_id) ON DELETE CASCADE,
    CONSTRAINT resultado_probe_execucao_unique UNIQUE (execucao_id),
    CONSTRAINT resultado_probe_palpite_coerente CHECK (
        (primary_guess_buraco_platform IS NULL
            AND primary_guess_angulo_deg_room IS NULL
            AND primary_guess_t_s IS NULL
            AND correct_guess IS NULL)
        OR (primary_guess_buraco_platform IS NOT NULL
            AND primary_guess_angulo_deg_room IS NOT NULL
            AND primary_guess_t_s IS NOT NULL
            AND correct_guess IS NOT NULL)
    ),
    CONSTRAINT resultado_probe_outro_trial CHECK (treino_trial_id <> trial_id)
);

CREATE INDEX idx_resultado_probe_trial_id ON resultado_probe (trial_id);

-- RN05 no esquema: só um trial phase='probe' recebe resultado de probe, e o alvo vem de
-- um trial phase='acquisition' do MESMO experimento. CHECK não enxerga outras tabelas,
-- por isso o gatilho.
CREATE FUNCTION resultado_probe_confere_fases() RETURNS trigger AS $$
DECLARE
    probe_fase TEXT;
    probe_exp INTEGER;
    treino_fase TEXT;
    treino_exp INTEGER;
BEGIN
    SELECT phase, experiment_id INTO probe_fase, probe_exp FROM trials WHERE id = NEW.trial_id;
    SELECT phase, experiment_id INTO treino_fase, treino_exp
        FROM trials WHERE id = NEW.treino_trial_id;
    IF probe_fase IS DISTINCT FROM 'probe' THEN
        RAISE EXCEPTION 'resultado_probe: o trial % não é probe (fase %)', NEW.trial_id, probe_fase;
    END IF;
    IF treino_fase IS DISTINCT FROM 'acquisition' OR treino_exp IS DISTINCT FROM probe_exp THEN
        RAISE EXCEPTION 'resultado_probe: o alvo histórico deve vir de um trial acquisition '
                        'do mesmo experimento (trial %)', NEW.treino_trial_id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER resultado_probe_confere_fases
    BEFORE INSERT OR UPDATE ON resultado_probe
    FOR EACH ROW EXECUTE FUNCTION resultado_probe_confere_fases();

COMMIT;
