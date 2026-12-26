# w2-73-audio2 — critérios de integração ASoC 7.3 (HW0, NAO-FLASHABLE)

Segunda dimensão sobre a `w1-73-audio` (inventário de superfícies): aqui
são os **critérios** FE/BE, taxas/formatos/canais, grafo DAPM, clocks,
DMA/AFE, DSP/offload, jack/accdet, ganho/limites, runtime-PM, firmware,
UCM, latência, rota de voz e ordem de probe — só em fonte, com lacuna
nomeada por dimensão. **DL0/FS19xx/playback/captura/mixer-write/
clock-enable/firmware-load/dsp-offload proibidos nesta lane**; nenhum
valor numérico (taxa, ganho, clock, período) é afirmado sem fonte
primária 7.3.

- `matriz.json` — 14 dimensões, todas com `acoes_permitidas=[]`.
  Evidência base é o snapshot 6.6 da w1 e **não transfere prova p/ 7.3**.
- `check_audio2.py <plano.json>` — checker fail-closed, tipos estritos
  (`0`/`"false"` ≠ `False`), chaves exatas (campo numérico extra como
  `taxa_hz` bloqueia), estado/risco presos à matriz, lacuna obrigatória,
  varredura anti-contrabando normalizada (acento/caixa não escapam).
  Teto: `CRITERIOS_OFFLINE_COMPLETOS_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
- `fixtures/` — 1 pass + 31 fails de 1 defeito.
- `run.sh` — pass tem que passar; toda fixture fail tem que bloquear.

Doc: `docs/swarm/w2-73-audio2.md`. Testes: `tests/test_swarm_w2_73_audio2.py`.
