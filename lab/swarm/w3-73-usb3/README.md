# w3-73-usb3 — maquina de estados DRD USB 7.3 (NAO-FLASHABLE, HW0)

Desenho offline fail-closed: 6 estados, 18 transicoes canonicas,
12 proibidas, matriz estado×gate 6×6, `authorizes=false` sempre.
Sem PHY/controller/TCPC/gadget/host/VBUS/role-switch reais.

- `spec.json` — fonte verificavel (estados, transicoes, gates, matriz).
- `checker.py` — `python3 checker.py [spec.json]`; PASS so p/ desenho inerte.
- `fixtures/` — 23 fixtures (1 PASS + 22 FAIL), ver `docs/swarm/w3-73-usb3.md`.
- Testes: `python3 -B -m unittest tests/test_swarm_w3_73_usb3.py -v`
  (a partir da raiz da arvore de staging).

Zero merge/delete/force/flash/reboot/UFS/DL0/escrita rodin; sem push.
