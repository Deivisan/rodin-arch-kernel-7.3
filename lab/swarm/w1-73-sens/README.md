# w1-73-sens — calibração/bias × ciclo de vida × armazenamento

NAO-FLASHABLE, HW=0, fail-closed, `authorizes=false`.

- `sens_check.py` — checker: recomputa a matriz 6×8×6=288 e exige
  igualdade estrita (bool≠int, `"false"`≠false, 0≠null, sem chave extra).
- `contract.json` — contrato gerado por `build_contract()`.
- `fixtures/negative.json` — 28 patches negativos, todos rejeitados.

Rodar: `python3 sens_check.py` (rc≠0 em qualquer desvio).
Sem escrita em NVRAM/persist/sensorhub, sem flash/reboot/UFS/DL0.
