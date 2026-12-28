# 25-placar3 — gps-connsys/checker + ledger3 (NAO-FLASHABLE)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Placar **nao sobe**: **54/190 = 28,42% offline, HW 0/190**, G5 blocked.
Decomposicao do pool legado: 37 -> **38 itemizadas**, 17 -> **16
unattributed**, `subsystems_without_cell=[]` (21/21 com celula).

- `scripts/check-rodin-gps-connsys.py` — checker fail-closed da fatia
  RO GPS de EMI (ro-gps-emi-size dtsi == C == 0xa0000, consys disabled,
  combo off, sem gps inventado). Teste: `tests/test_check_rodin_gps_connsys.py`.
- `ledger3.json` — delta sobre o ledger2 (lane 20) + integracao do
  staging placar3 pre-taxonomia (superado, nao somado), fontes pinadas
  por sha256. `check_placar3.py`/`gen_ledger3.py` da lane dependem de
  caminhos de staging fora do repo e nao entraram verbatim.
