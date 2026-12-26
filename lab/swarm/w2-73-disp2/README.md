# w2-73-disp2 — sequência do painel (offline, BLOCKED, NAO-FLASHABLE)

Checker fail-closed de forma da sequência power-on/off do painel
rodin (rails/reset/DCS/init/TE/backlight), kernel 7.3, HW=0.
Matriz canônica `NAO_EXTRAIDO` (null honesto); fixtures `EXTRAIDO`
são sintéticas. Detalhe em `docs/swarm/w2-73-disp2.md`.

```sh
lab/swarm/w2-73-disp2/run.sh   # matriz + fixtures pass
python3 -m unittest tests.test_swarm_w2_73_disp2 -v
```
