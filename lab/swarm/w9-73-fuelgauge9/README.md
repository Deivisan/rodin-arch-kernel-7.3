# w9-73-fuelgauge9 — coulomb counting / SoC offline (NAO-FLASHABLE)

Validador offline de plausibilidade de serie sintetica: integral de
corrente (coulomb) x delta SoC, monotonia do SoC por sinal da
corrente e coerencia tensao/corrente/temperatura. HW=0,
`authorizes=false`, calibracao nunca alegada, SoC nunca confiavel.
bq28z610 e referencia do 6.6, nao prova no 7.3.

```bash
bash lab/swarm/w9-73-fuelgauge9/run.sh
python3 -B -m unittest tests/test_swarm_w9_73_fuelgauge9.py -v
```
