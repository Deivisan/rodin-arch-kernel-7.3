# w15-73-audit15 — auditoria de desenho: presença null, sem log alegado

NAO-FLASHABLE, `NO_GO_AUDIT15`, `prova_hw=0`, `authorizes=false`
(e `authorizes_flash/probe/write=false`). Eixo: auditar artefatos de
desenho exigindo **presença `null` honesto** no rodin/MT6899 (nem
presente nem ausente afirmado sem prova em hardware) e **nenhum log
alegado** — sem dmesg/boot log/console citado, colado ou resumido
como evidência; `log`/`fonte_log`/`trecho_log`/`timestamp_log`
sempre `null`.

- `audit15_modelo.py` — constantes, matriz eixo×alvo e helpers.
- `audit15_gen.py` — gera os JSON do modelo (`--check` confere).
- `audit15_checker.py` — checker fail-closed multi-doc.
- `matriz.json`, `desenho.json`, `proibicoes.json` — docs juntos.
- `fixtures/` — 29 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w15-73-audit15/audit15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_audit15.py -v
```

PASS = desenho coerente e ainda NO_GO; não é prova de presença,
de ausência, de log ou de funcionamento no aparelho.
