# w5-73-placar5 — como citar 28,42% sem inflar (7.3, NAO-FLASHABLE)

> ⚠️ SUPERSEDED 27/12/2026: placar atual 85,26% (162/190) @04c4667, teto 88,95%, HW 0/190 NAO-FLASHABLE — ver docs/GATES-E-PLACAR.md

Kernel 7.3 **NAO-FLASHABLE**, prova HW = **0/190**, `authorizes=false`,
zero flash/reboot/UFS/GPT/DL0. Placar pinado: **28,42% offline =
54/190 células**. Esta lane não traz prova nova, não concede crédito e
não move número nenhum — delta só com prova auditada em lane do
subsistema, como sempre.

## Eixo novo

Os placares anteriores cobrem: pin da baseline (w1-73-placar), ledger
de deltas (w3-73-placar3), formato da evidência nomeada
(w4-73-placar2) e intake/snapshot de candidatas com crédito 0
(placar4/6/7/8). Nenhum audita a **representação** do número — e é aí
que placar infla sem ninguém mentir: "≈29%", "28,5%", "+1,85pp" por
uma célula, "27/95" trocando o denominador. Esta lane fecha essa
porta com aritmética exata (`Fraction`, half-up, nunca float/banker's).

## A grade

| quantidade | exato | citação canônica |
|---|---|---|
| offline | 54/190 = 540/19 % = 28,421052…% | **28,42%** (2dp) |
| HW | 0/190 | **0,00%** |
| 1 célula (degrau mínimo) | 10/19 pp = 0,526315…pp | **+0,53pp** |
| +1 célula, relativo | 1/54 = 1,851851…% | **+1,85%** (não pp!) |
| degrau anterior / seguinte | 53/190 · 55/190 | 27,89% · 28,95% |
| complemento | 136/190 | 71,58% |
| forma lossy (rotulada) | 0dp | 28% — nunca 29% (teto = inflação) |

Consequências travadas no checker:

- **28,43% é inalcancável**: nenhum `n/190` arredonda para ele em 2dp;
  citá-lo é inventar célula. Idem qualquer delta < 0,53pp.
- **pp ≠ %**: uma célula é +0,53pp e +1,85% relativo; trocar os dois
  infla 3,5×. Texto canônico distingue (`+0,53pp` vs `+1,85%`).
- **Fração reduzida ≠ denominador**: 27/95 vale como fração, mas
  células citam sempre 54/190 — denominador pinado não encolhe.
- **Marcos**: 30% = 57 células (+3, exato), 50% = 95 (+41, exato),
  75% exato é **inalcançável** na grade (142→74,74%, 143→75,26%;
  exige +89 e cita-se 75,26%), 100% = 190 (+136). Marco nunca
  arredonda para baixo: células necessárias são teto, não média.

## Checker fail-closed

`lab/swarm/w5-73-placar5/check_placar5.py` (rc=0 PASS / rc=3 BLOCKED)
valida `manifest.json` + fixtures: tipos estritos (bool≠int,
`"28.42"`/`"false"` string rejeitados), chaves exatas, cada claim
recomputa na precisão declarada, duplicadas/desconhecidas rejeitadas,
marcos recomputados por teto, travas e `authorizes=false` pinados.
Fixtures: 1 pass + 30 fail (inflação 28,43/28,5/29, HW inventado,
pp↔% trocado, denominador reduzido, marco 75 "exato", bool/string…).

```sh
python3 -B lab/swarm/w5-73-placar5/check_placar5.py
python3 -B -m unittest tests.test_swarm_w5_73_placar5 -v
# ou: lab/swarm/w5-73-placar5/run.sh
```
