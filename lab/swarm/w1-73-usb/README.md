# w1-73-usb — mapa USB 7.3 (NAO-FLASHABLE, HW0)

Desenho offline fail-closed: matriz função×gate 6×7, `authorizes=false`
sempre. Sem PHY/controller/TCPC/gadget/host/VBUS reais.

- `spec.json` — fonte verificável (funções, gates, matriz, identidade).
- `checker.py` — `python3 checker.py [spec.json]`; PASS só p/ desenho inerte.
- `fixtures/` — 20 fixtures (1 PASS + 19 FAIL), ver `docs/swarm/w1-73-usb.md`.
- Testes: `python3 -B -m unittest tests/test_swarm_w1_73_usb.py -v`
  (a partir da raiz da árvore de staging).

Zero merge/delete/force/flash/reboot/UFS/DL0/escrita rodin; sem push.
