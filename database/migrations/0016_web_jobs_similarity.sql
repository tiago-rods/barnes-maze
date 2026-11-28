-- Novo tipo de job do assistente web:
--   similarity — matriz DTW entre trajetórias (US-24), calculada SOB DEMANDA a partir
--                do Dashboard. Não é etapa do pipeline por trial (RN05): nenhum job a
--                enfileira sozinho. Não grava métrica no banco; só os arquivos em
--                data/reports/similarity/ (o registro em `jobs` não tem trial).
BEGIN;

ALTER TABLE jobs DROP CONSTRAINT jobs_kind_check;
ALTER TABLE jobs ADD CONSTRAINT jobs_kind_check CHECK (kind IN (
    'video_load', 'pose_infer', 'pose_demo', 'pose_series', 'pose_review_save',
    'events_discover', 'events_enter', 'metrics_displacement',
    'strategy_classify', 'trial_metrics', 'similarity'
));

COMMIT;
