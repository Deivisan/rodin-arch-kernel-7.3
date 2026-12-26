# w8-73-checkpatch8 — baseline/ratchet + fingerprint + waiver (offline)

NAO-FLASHABLE, hw=0, authorizes=false. Eixo novo vs `w1-73-checkpatch`
(ausencia do `checkpatch.pl`, modos, supressoes): aqui o tema e **nao
piorar depois que o gate existir** — identidade estavel de achado
(fingerprint sem linha absoluta), ratchet anti-regressao e waiver com
dono/escopo exato/expiracao. Baseline real segue **ausente**: contagens
`null`, politica nao vigente, nenhum waiver ativo. Cenarios de
`fixtures/` sao sinteticos e nunca viram baseline real.

```bash
python3 -B lab/swarm/w8-73-checkpatch8/checkpatch8_checker.py
python3 -B -m unittest tests/test_swarm_w8_73_checkpatch8.py -v
```

Modulos unicos prefixados: `checkpatch8_fingerprint.py`,
`checkpatch8_ratchet.py`, `checkpatch8_model.py`,
`checkpatch8_checker.py`. PASS = coerencia offline (PASS_NO_GO);
nunca autoriza load/flash/merge nem prova HW.
