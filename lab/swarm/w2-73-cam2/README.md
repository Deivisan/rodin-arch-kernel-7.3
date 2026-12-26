# w2-73-cam2 — gates de bring-up da câmera 7.3

NAO-FLASHABLE, HW=0, offline. `bringup_gates.json` (E0 offline,
E1–E6 bloqueadas por B1–B6 abertos, piloto não selecionado,
1 sensor/sem flash/sem AF quando o gate abrir) + `cam2_check.py`
fail-closed (rc0 gates consistentes / rc2 REJECT) +
`fixtures/fail_*.json`. Doc: `docs/swarm/w2-73-cam2.md`. Testes:
`python3 -B -m unittest tests.test_swarm_w2_73_cam2 -v`.
Nunca autoriza carga/bind/captura/flash/reboot/UFS; K05 não provado.
