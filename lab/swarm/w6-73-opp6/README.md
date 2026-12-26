# w6-73-opp6 — intake de coleta read-only de frequencias

NAO-FLASHABLE, HW=0, `authorizes=false`, `executar=false`. Eixo novo:
contrato de admissao de uma futura coleta HW 6.6 read-only
(`scaling_available_frequencies` por policy), sem executar coleta.
Endpoints HW 6.6: policy0 300-2100, policy4 400-3000, policy7
1000-3250 MHz. Tensao por OPP: lacuna sem extrapolar/interpolar,
sempre `null` — frequencia coletada nao prova tensao nem habilita enable.

```sh
sh lab/swarm/w6-73-opp6/run.sh
python3 -B -m unittest tests/test_swarm_w6_73_opp6.py -v
```
