# w3-73-fprint3 — checker sequenciamento fingerprint fail-closed (7.3)

**NAO-FLASHABLE, HW=0, `authorizes=false`, verdict BLOCKED.**
Offline, stdlib apenas. Sem push nesta lane.

- `matriz.json` — canônica: sequência `NAO_EXTRAIDO`, tudo null,
  gates `NAO-RODADO` (timing/polaridade/trigger reais não extraídos).
- `check_fprint3.py` — valida forma e consistência cruzada do
  sequenciamento (ordem power-on/off, reset/espera, IRQ×wakeup×
  suspend, bias pinctrl×trigger×wake, runtime-PM×wake) e
  privacidade (nenhum dado/operação biométrica). Ângulo distinto
  da w1 (descrição do sensor). Qualquer dúvida = FAIL (exit 1);
  sem argumentos = exit 2.
- `fixtures/` — 37 JSON de 1 linha: 4 pass de forma (sintéticas,
  não são a sequência do rodin) + 33 fail, um motivo cada.
- `run.sh` — roda o checker na matriz + fixtures pass.

Uso: `./run.sh` ou `python3 check_fprint3.py <arquivo.json> [...]`.
Testes: `python3 -m unittest tests.test_swarm_w3_73_fprint3` (da raiz).
Detalhe e política: `docs/swarm/w3-73-fprint3.md`.
