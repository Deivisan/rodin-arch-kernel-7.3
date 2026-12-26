# w6-73-audio6 — modelo formal de áudio 7.3 (HW0, NAO-FLASHABLE)

Sexta dimensão, eixo novo: `w1-73-audio` inventariou superfícies,
`w2-73-audio2` os critérios de integração ASoC, `w3-73-audio3`
regressão/contenção, `w4-73-audio4` cenários/política de rota e
`w5-73-audio5` proveniência/auditabilidade; aqui é **verificação formal
em papel** — modelo de estados, transições e invariantes: DL0/FS19xx e
DL1 como estados proibidos absorventes, ciclo de vida de card/stream,
invariantes DAPM e de exclusão FE/BE, alcançabilidade/estados mortos,
deadlock/livelock/fairness, composição FE/BE/codec, refinamento
6.6→7.3, contraexemplo mínimo, não-determinismo de ambiente, tempo
simbólico, estado de erro fail-closed, abstração DSP/firmware e
segurança × vivacidade — só em fonte, com lacuna nomeada.
**DL0/FS19xx e DL1 em quarentena crítica**: trocar DL0 por DL1 não é
saída, não é transição de fuga nem teste menor. Playback, captura,
chamada-voz, bt-sco, usb-audio, hdmi-audio, gravação, mixer-write,
clock-enable, firmware-load, blob-load, bypass-assinatura,
forjar-evidencia, forjar-contraexemplo, afrouxar-invariante,
promover-estado-proibido, assumir-transicao-sem-fonte, dsp-offload,
alsa-open, hw-params, trigger, regulator-enable, gpio-toggle e
suspend-cycle proibidos nesta lane; nenhum número (duração, período,
limiar) é afirmado sem fonte primária 7.3. Modelar uma transição não é
executá-la, e vivacidade nunca afrouxa invariante de segurança.

- `matriz.json` — 16 dimensões, todas com `acoes_permitidas=[]`.
  Evidência base é o snapshot 6.6 da w1 e **não transfere prova p/ 7.3**
  nem é refinamento sem relação de simulação declarada.
- `audio6_checker.py <plano.json>` — checker fail-closed, tipos
  estritos (`0`/`"false"` ≠ `False`), chaves exatas (campo extra como
  `timeout_ms` contrabandeado bloqueia), estado/risco/**gate** presos à
  matriz, proibidos exatamente o conjunto canônico (DL1 incluso; nem
  falta, nem extra), lacuna obrigatória, critério/evidência/lacuna
  distintos entre si, integridade da própria matriz conferida antes do
  plano e varredura anti-contrabando normalizada (acento/caixa e
  separador intra-palavra, ex. `a.play`, não escapam; inclui API ALSA,
  comandos BT/modem e ciclo de suspend). Teto:
  `MODELO_FORMAL_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
- `fixtures/` — 1 pass + 60 fails de 1 defeito.
- `run.sh` — pass tem que passar; toda fixture fail tem que bloquear.

Doc: `docs/swarm/w6-73-audio6.md`. Testes:
`tests/test_swarm_w6_73_audio6.py`.
