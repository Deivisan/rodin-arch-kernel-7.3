# w5-73-usb5 — descritores gadget USB 7.3 (NAO-FLASHABLE, HW0)

Desenho offline fail-closed: device/config/IAD/interfaces/endpoints
logicos/strings do gadget ECM xor ACM, VID/PID/serial/enderecos
null/TBD, matriz descritor×gate 9×6, `authorizes=false` sempre. Sem
PHY/controller/TCPC/configfs/UDC/enumeracao/host/VBUS reais.

- `spec.json` — fonte verificavel (descritores, composicoes, matriz).
- `usb5_checker.py` — `python3 usb5_checker.py [spec.json]`; PASS so
  p/ desenho inerte, rc != 0 em qualquer FAIL/ilegivel.
- `fixtures/` — 38 fixtures (1 PASS + 37 FAIL), ver
  `docs/swarm/w5-73-usb5.md`.
- Testes: `python3 -B -m unittest tests/test_swarm_w5_73_usb5.py -v`
  (a partir da raiz da arvore de staging).

Zero merge/delete/force/flash/reboot/UFS/DL0/escrita rodin; sem push.
