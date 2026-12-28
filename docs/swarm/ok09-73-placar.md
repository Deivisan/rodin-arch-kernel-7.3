# ok09-73-placar — decomposição do ledger 54/190 (7.3, NAO-FLASHABLE)

> ⚠️ SUPERSEDED 27/12/2026: placar atual 85,26% (162/190) @04c4667, teto 88,95%, HW 0/190 NAO-FLASHABLE — ver docs/GATES-E-PLACAR.md

Kernel 7.3 **NAO-FLASHABLE**, HW **0/190**, zero flash/reboot/UFS/GPT/DL0,
G5 `blocked`. Placar pinado: **54/190 = 28,42% offline**. Esta lane não
traz prova integrada nova, não concede crédito (crédito novo **0**) e não
move número nenhum. Base somente leitura @
`2cab468788ebbfae67cf09967f7ef2d257c3a947`.

## Decomposição só com prova

Nas fontes estreitas (README, placar w1/w3/w5/w8/w12, manifests w1/w3 —
sha256 pinados no ledger e conferidos contra a base) **não há lista de
células**: os 190 não são alocados por subsistema e as 54 não são
nomeadas; é agregado opaco (`preserved-7.3-staging-inventory`, 277
stagings), 21 subsistemas `not-reaudited`, 0 deltas. O README diz:
*"Crédito sem decomposição das 54 células seria double-count"*.

| eixo | total | itemizado c/ prova | opaco não-alocado | conta |
|---|---:|---:|---:|---|
| denominador | 190 | 0 | 190 | 0+190=190 |
| offline | 54 | 0 cell_ids | 54 | 54/190=28,42% |
| complemento | 136 | 0 | 136 | 54+136=190; 71,58% |
| HW | 0 | 0 | 0 | 0/190=0,00% |

Alocar peso por chute (ex. 190/21) ou converter artefato em célula
(296 `docs/swarm/*.md`, 298 `lab/swarm/*`, 372 `tests/*`, 127
`patches/rodin/*.patch` — remedidos @2cab468) seria inflar; o checker
bloqueia. 1 célula = +0,53pp; 55/190=28,95%; 57/190=30,00% (+3).

## O que destrava delta honesto

1. Taxonomia de célula (subsistema × tipo-de-prova) + alocação dos 190
   com `cell_id` únicos **antes** de qualquer crédito novo.
2. Reauditoria das 54 opacas uma a uma: `cell_id` + evidência
   (`rc=0`, sha256 completo, ref relativa) + lane-fonte ≠ reauditor —
   ou retração com motivo (o placar pode cair).
3. Só então delta pelo ledger w3 + hash-chain w8, baseline+score
   juntos. HW só com prova no aparelho + G5/OK do Deivison.

```sh
python3 -B lab/swarm/ok09-73-placar/check_ledger.py --repo .
```
