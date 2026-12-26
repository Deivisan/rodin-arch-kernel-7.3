# w4-73-audio4 — cenários/política de rota de áudio 7.3 (HW0, NAO-FLASHABLE)

Quarta dimensão: `w1-73-audio` inventariou superfícies,
`w2-73-audio2` os critérios de integração ASoC e `w3-73-audio3`
regressão/contenção; aqui são **cenários de uso e política de rota**
— mídia no alto-falante, chamada de voz, BT A2DP, BT SCO/HFP, USB
headset, HDMI/DP (hipótese), foco/ducking, notificação/alarme,
acessibilidade/TTS, privacidade do microfone, AEC/redução de ruído,
equalizador/efeitos, volume seguro, multiusuário, emergência e
fallback sem rota — só em fonte, com lacuna nomeada.
**DL0/FS19xx/playback/captura/chamada-voz/bt-sco/usb-audio/
hdmi-audio/gravação/mixer-write/clock-enable/firmware-load/
dsp-offload/alsa-open/hw-params/trigger/regulator-enable/
gpio-toggle/suspend-cycle proibidos nesta lane**; nenhum número
(volume seguro, latência BT, ganho de efeito) é afirmado sem fonte
primária 7.3. Fallback sem rota é fail-closed visível: nunca cai
silenciosamente para DL0/FS19xx.

- `matriz.json` — 16 dimensões, todas com `acoes_permitidas=[]`.
  Evidência base é o snapshot 6.6 da w1 e **não transfere prova p/ 7.3**.
- `check_audio4.py <plano.json>` — checker fail-closed, tipos estritos
  (`0`/`"false"` ≠ `False`), chaves exatas (campo numérico extra como
  `limite_db` bloqueia), estado/risco/**gate** presos à matriz,
  proibidos exatamente o conjunto canônico (nem falta, nem extra),
  lacuna obrigatória, varredura anti-contrabando normalizada
  (acento/caixa e separador intra-palavra, ex. `a-play`, não escapam;
  inclui API ALSA, comandos BT/modem e ciclo de suspend).
  Teto: `CENARIOS_OFFLINE_COMPLETOS_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
- `fixtures/` — 1 pass + 49 fails de 1 defeito.
- `run.sh` — pass tem que passar; toda fixture fail tem que bloquear.

Doc: `docs/swarm/w4-73-audio4.md`. Testes: `tests/test_swarm_w4_73_audio4.py`.
