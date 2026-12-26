# w11-73-firmware11 — request_firmware (desenho) rodin MT6899

**NAO-FLASHABLE · HW=0 · authorizes=false.** Staging sem push/flash, sem baixar firmware.

Eixo novo (sem docs/swarm/*firmware*/*fw* anteriores no repo 7.3): desenho de
`request_firmware`/`request_firmware_nowait` por subsistema (gpu, connsys, audio,
cam, isp, modem, bt, wifi, touch, charger, pmic, dsp) — nome esperado, modo
síncrono vs async e política de fallback quando o blob não existe.

Regras duras:
- `blobs: null` sempre — nenhum blob baixado, incluído ou hasheado nesta lane.
- `license_claim: null` sempre — licença de firmware vendor **nunca alegada**
  (nem redistribuível, nem GPL, nem proprietária-ok); desconhecida até prova documental.
- `present_on_device: null` — presença no aparelho não medida (HW=0).
- Fallback só `fail-closed`/`defer`/`disabled` — nunca "continuar sem fw" silencioso.
- Nome sem traversal/absoluto; sem URL de download no manifesto.

Validador: `lab/swarm/w11-73-firmware11/firmware11_validate.py` (fail-closed).
Fixtures pass/fail em `lab/swarm/w11-73-firmware11/fixtures/`.
Testes: `tests/test_swarm_w11_73_firmware11.py` (unittest).
