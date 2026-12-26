# w11-73-input11 — evdev capabilities + storm quarantine (desenho)

NAO-FLASHABLE, HW=0, `authorizes=false`. Desenho offline da ABI evdev
(touch MT × teclas ref66) e da quarentena de IRQ storm do touch no
kernel 7.3 do rodin/MT6899. Botões 114/115/116 só como referência 6.6;
~135 IRQ/s é sintoma 6.6, nunca limiar. Ver
`docs/swarm/w11-73-input11.md`.

- `input11_model.py` — matriz/contrato (fonte do recomputado)
- `input11_check.py` — checker fail-closed (stdlib)
- `contract.json` — contrato gerado do modelo
- `fixtures/negative.json` — 53 mutações de 1 defeito, todas rejeitadas

Rodar: `python3 input11_check.py` e
`python3 -m unittest tests.test_swarm_w11_73_input11` (da raiz da tree).
