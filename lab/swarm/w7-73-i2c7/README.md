# w7-73-i2c7 — gramática de transação I2C/SMBus (offline)

NAO-FLASHABLE, HW=0, `authorizes=false`. Sem probe/scan/bind/
transferência: o plano é papel, o checker só confere coerência.

- `i2c7_txn.py` — `check(doc) -> [erros]`, fail-closed, tipos estritos.
- `i2c7_check.py` — CLI: rc 0 coerente, 1 reprovado, 2 uso/IO/JSON.
- `fixtures/` — 4 pass + 28 fail (uma violação por arquivo).

Uso: `python3 i2c7_check.py fixtures/pass-combinado-7bit.json`
