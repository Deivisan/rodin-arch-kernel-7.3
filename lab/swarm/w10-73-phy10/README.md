# w10-73-phy10 — lifecycle generic PHY 7.3 (NAO-FLASHABLE, HW0)

Desenho offline fail-closed: init/exit, power_on/power_off, reset e
set_mode da XS-PHY (XS-PHY != TPHY, travado), pareamento e teardown
inverso, calibracao null, matriz operacao×gate 6×6,
`authorizes=false` sempre. Sem PHY/controller/TCPC/gadget/host/VBUS
reais, sem power-on nem calibracao executados.

- `spec.json` — fonte verificavel (ciclo de vida, calibracao,
  operacoes, transicoes/proibidas, matriz).
- `phy10_checker.py` — `python3 phy10_checker.py [spec.json]`; PASS
  so p/ desenho inerte, rc != 0 em qualquer FAIL/ilegivel.
- `fixtures/` — 47 fixtures (1 PASS + 46 FAIL), ver
  `docs/swarm/w10-73-phy10.md`.
- Testes: `python3 -B -m unittest tests/test_swarm_w10_73_phy10.py -v`
  (a partir da raiz da arvore de staging).

Zero merge/delete/force/flash/reboot/UFS/DL0/escrita rodin; sem push.
