# w3-73-audio3 — regressão/contenção de áudio 7.3 (HW0, NAO-FLASHABLE)

Terceira dimensão: `w1-73-audio` inventariou superfícies e
`w2-73-audio2` os critérios de integração ASoC; aqui são
**regressão/contenção/compatibilidade** — concorrência multi-stream,
xrun, timestamp, mmap/fronteira de período, hotplug, corrida
suspend/resume, rollback de probe parcial, permissão/ABI userspace,
compat de ioctls, observabilidade, sequência de energia do amp,
proteção térmica, persistência de calibração, compress vs PCM,
binding DT e dependências Kconfig — só em fonte, com lacuna nomeada.
**DL0/FS19xx/playback/captura/mixer-write/clock-enable/firmware-load/
dsp-offload/alsa-open/hw-params/trigger/regulator-enable/gpio-toggle/
suspend-cycle proibidos nesta lane**; nenhum número (limiar térmico,
período, tempo de power-up) é afirmado sem fonte primária 7.3.

- `matriz.json` — 16 dimensões, todas com `acoes_permitidas=[]`.
  Evidência base é o snapshot 6.6 da w1 e **não transfere prova p/ 7.3**.
- `check_audio3.py <plano.json>` — checker fail-closed, tipos estritos
  (`0`/`"false"` ≠ `False`), chaves exatas (campo numérico extra como
  `limiar_c` bloqueia), estado/risco presos à matriz, lacuna obrigatória,
  varredura anti-contrabando normalizada (acento/caixa não escapam;
  inclui API ALSA de abertura/parâmetros/trigger e ciclo de suspend).
  Teto: `REGRESSAO_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
- `fixtures/` — 1 pass + 40 fails de 1 defeito.
- `run.sh` — pass tem que passar; toda fixture fail tem que bloquear.

Doc: `docs/swarm/w3-73-audio3.md`. Testes: `tests/test_swarm_w3_73_audio3.py`.
