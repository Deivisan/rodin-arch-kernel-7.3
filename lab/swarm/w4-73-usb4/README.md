# w4-73-usb4 — ordem bring-up/teardown USB 7.3 (NAO-FLASHABLE, HW0)

Desenho offline fail-closed: 10 passos, prefixo comum de 4,
trilha gadget (7) e host (6), teardown = inverso exato, rollback de
fault = inverso do prefixo concluido, matriz passo×gate 10×6,
`authorizes=false` sempre. Sem PHY/controller/TCPC/gadget/UDC/host/
VBUS reais.

- `spec.json` — fonte verificavel (passos, ordens, gates, matriz).
- `checker.py` — `python3 checker.py [spec.json]`; PASS so p/ desenho inerte.
- `fixtures/` — 28 fixtures (1 PASS + 27 FAIL), ver `docs/swarm/w4-73-usb4.md`.
- Testes: `python3 -B -m unittest tests/test_swarm_w4_73_usb4.py -v`
  (a partir da raiz da arvore de staging).

Zero merge/delete/force/flash/reboot/UFS/DL0/escrita rodin; sem push.
