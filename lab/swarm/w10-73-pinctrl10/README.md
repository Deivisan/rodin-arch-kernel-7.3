# w10-73-pinctrl10 — proveniência de defines pinfunc

NAO-FLASHABLE, HW=0, `authorizes=false`. Checker fail-closed da
gramática/proveniência dos defines citados de `mt6899-pinfunc.h`
(fonte primária citada, fora do corpus): só os 17 mux0 provados
(0064) podem ser `proven-mux0`; função alternativa é invenção.

```sh
python3 lab/swarm/w10-73-pinctrl10/pinctrl10_check.py --fixtures
python3 -B -m unittest tests.test_swarm_w10_73_pinctrl10
```

PASS = forma/proveniência apenas; não autoriza HW, flash ou escrita.
