# w5-73-audio5 — proveniência/auditabilidade de áudio 7.3 (HW0, NAO-FLASHABLE)

Quinta dimensão, eixo novo: `w1-73-audio` inventariou superfícies,
`w2-73-audio2` os critérios de integração ASoC, `w3-73-audio3`
regressão/contenção e `w4-73-audio4` cenários/política de rota; aqui é
**proveniência e auditabilidade da cadeia de áudio** — fonte primária,
hash/versão de artefatos, licença e assinatura de blob/firmware,
divergência vendor × upstream, rastreio patch→evidência, config
reprodutível, SBOM, documentação/binding, registro de decisão (ADR),
expiração do snapshot, conflito de fontes, redação de logs e
reprodução offline determinística — só em fonte, com lacuna nomeada.
**DL0/FS19xx e DL1 em quarentena crítica**: trocar DL0 por DL1 não é
saída, não é rota alternativa nem teste menor. Playback, captura,
chamada-voz, bt-sco, usb-audio, hdmi-audio, gravação, mixer-write,
clock-enable, firmware-load, blob-load, bypass-assinatura,
forjar-evidencia, dsp-offload, alsa-open, hw-params, trigger,
regulator-enable, gpio-toggle e suspend-cycle proibidos nesta lane;
nenhum número é afirmado sem fonte primária 7.3. Evidência expirada ou
fonte em conflito não sustenta desenho em silêncio.

- `matriz.json` — 16 dimensões, todas com `acoes_permitidas=[]`.
  Evidência base é o snapshot 6.6 da w1 e **não transfere prova p/ 7.3**.
- `audio5_checker.py <plano.json>` — checker fail-closed, tipos
  estritos (`0`/`"false"` ≠ `False`), chaves exatas (campo extra como
  `resumo_hex` contrabandeado bloqueia), estado/risco/**gate** presos à
  matriz, proibidos exatamente o conjunto canônico (DL1 incluso; nem
  falta, nem extra), lacuna obrigatória, varredura anti-contrabando
  normalizada (acento/caixa e separador intra-palavra, ex. `a.play`,
  não escapam; inclui API ALSA, comandos BT/modem e ciclo de suspend).
  Teto: `PROVENIENCIA_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
- `fixtures/` — 1 pass + 53 fails de 1 defeito.
- `run.sh` — pass tem que passar; toda fixture fail tem que bloquear.

Doc: `docs/swarm/w5-73-audio5.md`. Testes: `tests/test_swarm_w5_73_audio5.py`.
