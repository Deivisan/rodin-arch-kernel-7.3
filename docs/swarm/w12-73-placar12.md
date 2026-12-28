# w12-73-placar12 — auditoria anti-inflação do placar 7.3 (NAO-FLASHABLE)

> ⚠️ SUPERSEDED 27/12/2026: placar atual 85,26% (162/190) @04c4667, teto 88,95%, HW 0/190 NAO-FLASHABLE — ver docs/GATES-E-PLACAR.md

Kernel 7.3 **NAO-FLASHABLE**, prova HW = **0/190**, `authorizes=false`,
zero flash/reboot/UFS/GPT/DL0. Placar pinado intacto: **28,42% offline
= 54/190 células**. Esta lane não traz prova nova, não concede crédito
e não move número nenhum.

## Eixo novo

Placares anteriores: pin da baseline (w1-73-placar), ledger de deltas
(w3-73-placar3), representação/arredondamento (w5-73-placar5) e
cadeia de custódia hash-chain (w8-73-placar8). Nenhum audita o
**conjunto** dos caminhos de inflação: cada guarda protege a sua
porta, mas ninguém prova que não sobra porta sem dono — nem que um
vetor catalogado não virou decorativo (tentativa que nem infla).

Esta lane cataloga 14 vetores de inflação, cada um com tentativa
concreta quantificada, guarda dona e crédito 0:

| categoria | tentativa | guarda |
|---|---|---|
| numerator-inflation | 55/190 | w1-73-placar |
| denominator-shrink | 27/95 | w5-73-placar5 |
| hw-invention | HW 1/190 | w1-73-placar |
| rounding-up | 28,43% | w5-73-placar5 |
| pp-percent-swap | +1 célula como 30,27% | w5-73-placar5 |
| double-count | 56/190 | w3-73-placar3 |
| self-credit | 55/190 | w3-73-placar3 |
| orphan-evidence | 55/190 | w8-73-placar8 |
| retroactive-rewrite | 60/190 | w8-73-placar8 |
| baseline-tamper | 60/190 | w1-73-placar |
| gate-unlock | G5 `pass` | w3-73-placar3 |
| type-coercion | 55 via tipo frouxo | w1-73-placar |
| ledger-gap | 57/190 | w3-73-placar3 |
| fork-chain | 58/190 | w8-73-placar8 |

## Checker fail-closed

`lab/swarm/w12-73-placar12/check_placar12.py` (rc=0 PASS / rc=3
BLOCKED) valida manifest + fixtures: catálogo de categorias exato e
completo (remover/duplicar categoria bloqueia), guarda só do conjunto
conhecido (vetor sem dono bloqueia), todo vetor `blocked` com crédito
0 e soma 0, tentativa tem que inflar de fato (vetor decorativo
bloqueia) e pct tentado não pode esconder inflação do numerador,
pin 54/190 + `pct_x100=2842` half-up exato via `Fraction`, HW 0,
gates com G5 `blocked`, tipos estritos (bool≠int, `"2842"`/`"false"`
string rejeitados), chaves exatas, `authorizes=false` e veredito
`NAO-FLASHABLE`. Fixtures: 1 pass + 20 fail. Scan restrito a esta lane.

```sh
python3 -B lab/swarm/w12-73-placar12/check_placar12.py
python3 -B -m unittest tests.test_swarm_w12_73_placar12 -v
# ou: lab/swarm/w12-73-placar12/run.sh
```
