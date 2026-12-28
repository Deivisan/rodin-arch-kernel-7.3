# w8-73-placar8 — cadeia de custódia do placar 7.3 (NAO-FLASHABLE)

> ⚠️ SUPERSEDED 27/12/2026: placar atual 85,26% (162/190) @04c4667, teto 88,95%, HW 0/190 NAO-FLASHABLE — ver docs/GATES-E-PLACAR.md

Kernel 7.3 **NAO-FLASHABLE**, prova HW = **0/190**, `authorizes=false`,
zero flash/reboot/UFS/GPT/DL0. Placar pinado: **28,42% offline =
54/190 células**. Esta lane não traz prova nova, não concede crédito e
não move número nenhum — delta só com prova auditada em lane do
subsistema, como sempre.

## Eixo novo

Placares anteriores: pin da baseline (w1-73-placar), ledger de deltas
(w3-73-placar3), formato da evidência nomeada (placar2), intake de
candidatas com crédito 0 (placar4/6/7/fx8) e representação/arredondamento
(w5-73-placar5). Nenhum impede **reescrita retroativa**: trocar um
snapshot antigo (lane, células, evidência) mantendo o número final
pinado — o placar continua 28,42%, mas a história foi adulterada.

Esta lane fecha essa porta com uma **hash-chain** de snapshots: cada elo
carrega `prev_sha256 = sha256(elo anterior canônico)` (JSON com chaves
ordenadas, separadores fixos). Adulterar, reordenar, remover (gap),
inserir elo retroativo ou bifurcar (dois elos com o mesmo `prev`)
quebra a cadeia e o checker bloqueia (fail-closed, rc=3).

## A cadeia real (delta 0 em tudo)

| seq | lane | offline | delta | evidência |
|---|---|---|---|---|
| 0 | w1-73-placar (gênesis, `prev` = zeros) | 54/190 | 0 | null |
| 1 | w3-73-placar3 | 54/190 | 0 | null |
| 2 | w5-73-placar5 | 54/190 | 0 | null |
| 3 | w8-73-placar8 (esta lane) | 54/190 | 0 | null |

Head da cadeia == manifest (`offline_cells`, `pct_x100=2842` =
28,42% half-up exato via `Fraction`, nunca float).

## Regras travadas no checker

- Gênesis pinada: baseline 54/190, delta 0, `prev` zeros, evidência
  `null` — nem refazendo a cadeia inteira se infla a origem.
- `seq` contíguo desde 0, lanes `w<N>-73-placar<N>` únicas, `prev`
  único (sem bifurcação) e igual ao hash do elo anterior.
- Movimento só com prova: `delta != 0` exige evidência com `rc=0`
  (int estrito), sha256 completo e ref relativa (sem absoluto/`..`/URL);
  evidência sem delta (prova órfã) também bloqueia.
  `offline == anterior + delta` sempre.
- HW pinado 0 em manifest e em todo elo; denominador 190; tipos
  estritos (bool ≠ int, `"28.42"`/`"false"` string rejeitados); chaves
  exatas; `authorizes=false` e veredito `NAO-FLASHABLE` em todo elo —
  elo novo nunca autoriza flash.
- Fixture sintética de delta +1 com prova pinada (55/190 = 28,95%)
  prova a aritmética; **não é prova real** e não entra no manifest.

## Verificação

```sh
python3 -B lab/swarm/w8-73-placar8/check_placar8.py
python3 -B -m unittest tests.test_swarm_w8_73_placar8 -v
# ou: lab/swarm/w8-73-placar8/run.sh
```

Fixtures: 2 pass + 22 fail (reescrita retroativa, reordenação, gap,
bifurcação, inserção retroativa, gênesis inflada/prev trocado, delta
sem prova/rc≠0/sha curto/ref absoluta, HW inventado, authorizes
true/string, pct inflado/string, bool, denominador, head divergente,
lane duplicada, chave desconhecida, vazio). Scan do checker restrito
a esta lane (sem IP nem caminho de home).
