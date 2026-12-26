# w1-73-regulator

Checker offline fail-closed do modelo sintetico de rails PMIC
(supply/dropout/seletores/settle/consumidores). **NAO-FLASHABLE,
HW=0%, gate real aberto** — nao le `/sys`, nao boota, nao toca
hardware/UFS/rodin, nao e captura de DTS/PMIC real.

- `regulator.py <fixture.json> [--json] [--expect-head <sha256>]`
  (exit 0 = `OFFLINE_PASS_GATE_OPEN`, 1 = FAIL, 2 = erro de leitura)
- `fixtures/` — 3 pass + 24 fail de 1 defeito
- `run.sh` — roda todas as fixtures e os testes da lane
- Doc completa: `docs/swarm/w1-73-regulator.md`
