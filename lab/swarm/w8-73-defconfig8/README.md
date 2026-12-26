# w8-73-defconfig8 — composição de fragmentos defconfig (7.3, HW=0)

NAO-FLASHABLE. Eixo: álgebra de composição entre camadas de fragmento
(precedência last-wins, `not-set` explícito vs ausência, conflitos
declarados, hash canônico do resolvido). Não decide símbolos novos
(w1-73-defconfig) nem RR/consumidores/custo (lanes cfg).

- `defconfig8_policy.py` — camadas, tipos, invariantes do final.
- `defconfig8_checker.py` — checker fail-closed; teto é pedir revisão.
- `defconfig8_gen.py` — regenera `matriz.json` e `fixtures/`.
- `run.sh` — checker na fixture pass + testes da lane.

`authorizes=false`, `executar=false`, `hw=0`. Sem build, sem flash.
