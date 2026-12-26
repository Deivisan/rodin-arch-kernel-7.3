# w1-73-bt — decisão de transporte Bluetooth (7.3, HW0)

Offline, NAO-FLASHABLE, `authorizes=false`/`executes=false` sempre.
Valida pacote sanitizado (enums/bool/contadores) sobre o transporte BT
declarado no plano 7.3/MT6899: chrdev vendor `/dev/stpbt` (BEIF, sem
claim BlueZ/HCI), ponte VHCI (só com desenho revisado + `BT_HCIVHCI`) ou
HCIUART (só com nó UART provado). Inventário pinado (FW na EMI,
`BT_FW.cfg` 999 B) é BLOCK se faltar; BMS/L3/recuperação/operador único
faltando é DEFER. Sem MAC/IRK/chave, zero rádio/pareamento/flash/UFS/DL0.

```sh
python3 check_w1_73_bt.py evidence.example.json   # PASS, exit 0
python3 check_w1_73_bt.py --fixtures fixtures.json
python3 gen_fixtures.py  # regenera matriz/exemplo/fixtures (determinístico)
python3 -m unittest tests.test_swarm_w1_73_bt  # da raiz do repo
```

Exit: 0 PASS (plano offline coerente, segue NAO-FLASHABLE), 3 DEFER, 2 BLOCK.
Doc: `docs/swarm/w1-73-bt.md`.
