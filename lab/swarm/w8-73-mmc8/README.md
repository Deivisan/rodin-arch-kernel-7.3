# w8-73-mmc8 — FSM de protocolo MMC/SD (offline)

NAO-FLASHABLE, `NO_GO_MMC8`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Eixo novo vs `w1-73-mmc`
(inventário estático host/slot/parâmetros): aqui a dinâmica —
máquina de estados de identificação, transições proibidas e
política de erro/retry. Taxonomia genérica SD/MMC não prova slot,
host ou cartão no rodin/MT6899; estado real é `desconhecido`.
UFS é o storage principal, fora de escopo e intocado.

- `mmc8_fsm.py` — constantes (estados, transições modeladas,
  comandos de escrita proibidos, proibições, classes de erro).
- `mmc8_checker.py` — checker fail-closed multi-doc.
- `maquina-estados.json`, `transicoes-proibidas.json`,
  `politica-erro.json` — documentos validados em conjunto.
- `fixtures/` — 28 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w8-73-mmc8/mmc8_checker.py
python3 -B -m unittest tests/test_swarm_w8_73_mmc8.py -v
```
