# w6-73-wifi6 — contrato L3 Wi-Fi no 7.3 (rodin/MT6899)

**NAO-FLASHABLE, HW0/offline, `authorizes=false`.** Nenhum lease DHCP,
consulta DNS, mudança de rota/sysctl, RF, scan, connect, flash, reboot,
UFS ou DL0. Sem push a partir desta staging.

Eixo novo vs w1–w5: depois do port (w1), fecho gen4m (w2), runtime
(w3), segurança/mobilidade L2 (w4) e datapath (w5), esta lane desenha
o **contrato L3** — endereçamento, resolver/DNS, rotas/RA e
falha/retry — sem nenhum endereço, hostname ou servidor no manifesto.

- `manifest.json` — desenho honesto: só G0 passa, `offline_percent=20`,
  pré-requisito w5 `blocked-datapath`, `hw_percent=0`.
- `matriz.json` — gates, invariantes e riscos.
- `wifi6_checker.py` — checker fail-closed (stdlib).
- `wifi6_gen_fixtures.py` — regenera manifesto + fixtures
  (2 PASS, 67 negativas).

```sh
python3 lab/swarm/w6-73-wifi6/wifi6_checker.py            # PASS_OFFLINE gates=1/5
python3 lab/swarm/w6-73-wifi6/wifi6_checker.py --fixtures # 69/69
python3 -m unittest tests.test_swarm_w6_73_wifi6
```

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
