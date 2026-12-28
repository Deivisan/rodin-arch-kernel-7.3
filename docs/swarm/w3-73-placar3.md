# w3-73-placar3 — ledger de deltas do placar 7.3 (NAO-FLASHABLE)

> ⚠️ SUPERSEDED 27/12/2026: placar atual 85,26% (162/190) @04c4667, teto 88,95%, HW 0/190 NAO-FLASHABLE — ver docs/GATES-E-PLACAR.md

Lane de placar do kernel 7.3 (rodin / MT6899). **NAO-FLASHABLE**: zero
flash/reboot/UFS/GPT/DL0, G5 `blocked`; sem OK explícito do Deivison
nada muda. Esta lane não executa hardware nem autoriza flash.

## O que ela acrescenta

A w1-73-placar pina o score na baseline; a w6-73-placar3 faz intake de
candidatas. Esta lane audita o **movimento** entre snapshots — o ledger
de deltas que qualquer subida/descida futura do placar terá de atravessar:

```
current.offline == baseline.offline + sum(delta.cells)   # tem que fechar
```

| eixo | valor | conta |
|---|---|---|
| offline | **28,42%** | 54/190 células provadas offline (baseline pinada) |
| HW | **0%** | HW 0/190 — nenhuma prova em hardware no 7.3 |
| deltas registrados | **0** | esta lane não traz prova nova; score == baseline |

## Regras do ledger (checker fail-closed)

`lab/swarm/w3-73-placar3/check_placar3.py` rejeita, entre outros:

- score que sobe/desce sem delta, ou ledger que não fecha na soma;
- delta no eixo HW (sempre FAIL: HW pinado em 0, G5 `blocked`);
- célula contada duas vezes (`cell_ids` únicos no ledger inteiro,
  prefixo = subsistema do delta, `len(cell_ids) == |cells|`);
- crédito da própria lane do placar, ou re-auditoria pela lane-fonte
  ou pelo placar — fonte e re-auditor são lanes `w<N>-73-*` distintas;
- evidência vazia, `rc != 0`, sha256 ausente/curto (no ledger, `null`
  não passa: movimento sem prova pinada não conta), ref absoluta/`..`/URL;
- retração (`cells < 0`) sem motivo; crédito com motivo (use retração);
- baseline adulterada, denominador ≠ 190, percentual que não recomputa
  (`round(100*n/190, 2)`), HW ≠ 0, tipos frouxos (bool ≠ int,
  `"28.42"`/`"false"` string rejeitados), chaves desconhecidas;
- matriz de 21 subsistemas divergente, gates fora do pinado
  (G0 `pass-offline`, G1–G4 `pending`, G5 `blocked`) — delta offline
  nunca fecha gate nem desbloqueia o G5;
- `flashable`/`authorizes_flash`/`executes_hardware` ≠ `false`,
  veredito ≠ `NAO-FLASHABLE`, kernel ≠ 7.3, travas removidas.

Fixtures sintéticas de crédito (+2 → 56/190 = 29,47%) e retração
(−1 → 53/190 = 27,89%) provam a aritmética; **não são prova real** e
não entram no `manifest.json`, que segue honesto com 0 deltas.

## Verificação

```sh
python3 lab/swarm/w3-73-placar3/check_placar3.py
python3 -m unittest tests.test_swarm_w3_73_placar3 -v
# ou: lab/swarm/w3-73-placar3/run.sh
```
