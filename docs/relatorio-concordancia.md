# Relatório de concordância humano-máquina (US-29)

Gerado em 2026-11-28 14:49 UTC por `barnes report concordancia`. Não edite à mão:
gere de novo depois de cada rodada de validação.

**Status geral: bloqueado (sem referência).**

## Declarações

- Definições em uso: `versao_definicoes = decisoes-equipe-2026-11-12-sem-G3`.
- **O portão G3 não foi fechado**: `docs/definicoes-metricas.md` continua RASCUNHO, sem aceite escrito do laboratório.
- **Nenhum limiar foi calibrado contra anotação humana.** Os limiares são decisões da equipe (`docs/decisoes-sem-laboratorio.md`).
- Este relatório só consolida rodadas já registradas pelas outras histórias; nenhuma comparação é feita aqui. Uma seção só sai aprovada se a rodada mais recente da fonte foi uma comparação real aprovada.
- A comparação de hazard ratios automáticos × manuais (US-25, cenário 2) também depende de um `trials.csv` manual e não foi feita (§5.1).

## Resumo

| História | Métrica | Critério | Valor obtido | Diferença | Status |
|---|---|---|---:|---:|---|
| US-08 | erro mediano da pose / comprimento do corpo, no teste congelado | < 0.5 corpo no global e em cada região (centro, borda, buraco), por ponto e agregado, sem predição ausente | — | — | bloqueado (sem referência) |
| US-12 | erro absoluto do tempo de descoberta contra o observador (D3) | \|erro\| <= 0.5 s em todas as ocorrências pareadas, sem ausentes nem eventos extras | — | — | bloqueado (sem referência) |
| US-13 | erro absoluto do tempo de entrada contra o observador (D3) | \|erro\| <= 0.3 s em todas as ocorrências pareadas, sem ausentes nem eventos extras | — | — | bloqueado (sem referência) |
| US-15 | concordância da sequência de buracos checados com D3 | >= 0.95 (fração de posições coincidentes) | — | — | bloqueado (sem referência) |
| US-16 | latência ao alvo contra a cronometragem manual | \|erro\| <= 1 s (CARDS RN01) | — | — | bloqueado (sem referência) |
| US-17 | contagem de erros contra a contagem manual | \|diferença\| <= 1 erro (CARDS RN01) | — | — | bloqueado (sem referência) |
| US-18 | r de Pearson da distância automática com a medida manual | r >= 0.95 | — | — | bloqueado (sem referência) |
| US-21 | kappa de Cohen entre a estratégia da regra (US-20) e o observador | kappa >= 0.7 no subconjunto de avaliação | — | — | bloqueado (sem referência) |

## Seções

### US-08 — erro mediano da pose / comprimento do corpo, no teste congelado

- Critério: < 0.5 corpo no global e em cada região (centro, borda, buraco), por ponto e agregado, sem predição ausente.
- Valor obtido: — · diferença para o critério: —.
- Status: **bloqueado (sem referência)** — nenhuma avaliação de `barnes pose evaluate` encontrada em `data/pose/evaluations`.
- Rodadas encontradas: 0

### US-12 — erro absoluto do tempo de descoberta contra o observador (D3)

- Critério: |erro| <= 0.5 s em todas as ocorrências pareadas, sem ausentes nem eventos extras.
- Valor obtido: — · diferença para o critério: —.
- Status: **bloqueado (sem referência)** — nenhuma rodada de `barnes events calibrate --kind descoberta`; não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1).
- Rodadas encontradas: 0

### US-13 — erro absoluto do tempo de entrada contra o observador (D3)

- Critério: |erro| <= 0.3 s em todas as ocorrências pareadas, sem ausentes nem eventos extras.
- Valor obtido: — · diferença para o critério: —.
- Status: **bloqueado (sem referência)** — nenhuma rodada de `barnes events calibrate --kind entrada`; não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1).
- Rodadas encontradas: 0

### US-15 — concordância da sequência de buracos checados com D3

- Critério: >= 0.95 (fração de posições coincidentes).
- Valor obtido: — · diferença para o critério: —.
- Status: **bloqueado (sem referência)** — nenhuma comparação de `barnes events sequence --annotations`; não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1).
- Rodadas encontradas: 0

### US-16 — latência ao alvo contra a cronometragem manual

- Critério: |erro| <= 1 s (CARDS RN01).
- Valor obtido: — · diferença para o critério: —.
- Status: **bloqueado (sem referência)** — comparação não realizada: não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1); não há ferramenta de comparação.
- Rodadas encontradas: 0

### US-17 — contagem de erros contra a contagem manual

- Critério: |diferença| <= 1 erro (CARDS RN01).
- Valor obtido: — · diferença para o critério: —.
- Status: **bloqueado (sem referência)** — comparação não realizada: não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1); não há ferramenta de comparação.
- Rodadas encontradas: 0

### US-18 — r de Pearson da distância automática com a medida manual

- Critério: r >= 0.95.
- Valor obtido: — · diferença para o critério: —.
- Status: **bloqueado (sem referência)** — nenhuma rodada de `barnes metrics distance-validate`; não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1).
- Rodadas encontradas: 0

### US-21 — kappa de Cohen entre a estratégia da regra (US-20) e o observador

- Critério: kappa >= 0.7 no subconjunto de avaliação.
- Valor obtido: — · diferença para o critério: —.
- Status: **bloqueado (sem referência)** — nenhuma rodada de `barnes strategy agreement`; não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1).
- Rodadas encontradas: 0

## Pendências abertas

- **US-08** (bloqueado (sem referência)): nenhuma avaliação de `barnes pose evaluate` encontrada em `data/pose/evaluations`.
- **US-12** (bloqueado (sem referência)): nenhuma rodada de `barnes events calibrate --kind descoberta`; não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1).
- **US-13** (bloqueado (sem referência)): nenhuma rodada de `barnes events calibrate --kind entrada`; não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1).
- **US-15** (bloqueado (sem referência)): nenhuma comparação de `barnes events sequence --annotations`; não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1).
- **US-16** (bloqueado (sem referência)): comparação não realizada: não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1); não há ferramenta de comparação.
- **US-17** (bloqueado (sem referência)): comparação não realizada: não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1); não há ferramenta de comparação.
- **US-18** (bloqueado (sem referência)): nenhuma rodada de `barnes metrics distance-validate`; não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1).
- **US-21** (bloqueado (sem referência)): nenhuma rodada de `barnes strategy agreement`; não há anotação manual do laboratório nem fonte pública com pontuação humana (docs/decisoes-sem-laboratorio.md §5.1).

## Trials com fps variável

As tolerâncias de tempo (0,5 s na descoberta, 0,3 s na entrada) e as velocidades pressupõem fps constante. Nestes trials os tempos são aproximados (US-01 RN03): uma comparação aprovada vale com essa ressalva, e uma reprovada pode ser efeito da base temporal.

Nenhum trial entrou em comparação, então não há trial a sinalizar.

## Revisão com a equipe (SCRUM-308)

Antes de anexar este relatório à ata de aceite, a equipe revisa cada seção e cada pendência. É um passo de pessoas, não de código: registrar aqui a data e quem revisou.

| Data | Revisado por | Observações |
|---|---|---|
| | | |
