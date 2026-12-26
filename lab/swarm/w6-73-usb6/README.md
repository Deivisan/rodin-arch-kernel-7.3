# w6-73-usb6 — requisicoes EP0/CDC USB 7.3 (NAO-FLASHABLE, HW0)

Desenho offline fail-closed: setup packet, requisicoes standard e
CDC ECM/ACM, politica de stall, valores null/TBD (endereco, baud,
DTR/RTS, break, MAC, filter), matriz requisicao×gate 11×6,
`authorizes=false` sempre. Sem PHY/controller/TCPC/configfs/UDC/
enumeracao/host/VBUS reais.

- `spec.json` — fonte verificavel (regras EP0, requisicoes, matriz).
- `usb6_checker.py` — `python3 usb6_checker.py [spec.json]`; PASS so
  p/ desenho inerte, rc != 0 em qualquer FAIL/ilegivel.
- `fixtures/` — 40 fixtures (1 PASS + 39 FAIL), ver
  `docs/swarm/w6-73-usb6.md`.
- Testes: `python3 -B -m unittest tests/test_swarm_w6_73_usb6.py -v`
  (a partir da raiz da arvore de staging).

Zero merge/delete/force/flash/reboot/UFS/DL0/escrita rodin; sem push.
