# w4-73-audio4 (7.3, offline HW0, NAO-FLASHABLE) — cenários/política de rota sem DL0

Owns: `lab/swarm/w4-73-audio4/**`, `docs/swarm/w4-73-audio4.md`,
`tests/test_swarm_w4_73_audio4.py`. Zero HW/flash/reboot/UFS/merge/delete/
force. **DL0/FS19xx/playback proibidos sempre nesta lane** (playback
DL0/FS19xx já derrubou o aparelho); captura, chamada de voz, BT SCO,
USB-audio, HDMI-audio, gravação, mixer-write, clock-enable,
firmware-load, dsp-offload, alsa-open, hw-params, trigger,
regulator-enable, gpio-toggle e suspend-cycle também não são
autorizados aqui — `executar=false`/`authorizes=false` são invariantes
do checker, e o teto é pedir revisão.

## Relação com w1/w2/w3 e não-objetivos

A `w1-73-audio` inventariou **superfícies** (DL0, FS19xx, DL1, UL2,
ADDA mux, mt6368/accdet, vaud18, BT-CVSD, USB, hipótese mt6375), a
`w2-73-audio2` os **critérios de integração** (FE/BE, taxas/formatos,
DAPM, clocks, DMA/AFE, DSP, jack, ganho, PM, firmware, UCM, latência,
voz, probe) e a `w3-73-audio3` **regressão/contenção** (concorrência,
xrun, hotplug, corrida PM, rollback, ABI, energia, térmica,
calibração, binding, Kconfig). Esta lane audita a quarta dimensão:
**cenários de uso e política de rota** — qual cenário pode pedir qual
rota, quem tem prioridade, o que é prometido ao usuário e o que
acontece sem rota válida — sem repetir inventário, critérios nem
regressão, e sem promover nada deles.
Não-objetivos: tocar mídia/alarme/TTS, discar/atender chamada,
parear/conectar BT, plugar USB p/ enumerar, gravar p/ testar
privacidade, aplicar efeito, subir volume p/ ouvir o limite ou
afirmar volume seguro/latência BT/ganho sem fonte primária 7.3
nomeada. "Só um toque de notificação" e "só parear p/ ver" são
execução disfarçada. HDMI/DP e AEC/NS sem fonte primária são
quarentena: hipótese não vira cenário prometido.

## Evidência base (6.6 — não transfere prova p/ 7.3)

Da w1/w2/w3: card `mt6899mt6368`; Playback_1 `playback0→DL0`,
Playback_12 `playback1→DL1`, Capture_7 `capture2→UL2`; `spk-i2s`
I2S_OUT0/IN0 com backend associando FS19xx; `mt6368codec`/`accdet`,
`mt6368_vaud18` disabled/0 users; ganho/firmware/proteção do FS19xx
não provados. Isso não prova política de cenário, prioridade de
foco, comutação SCO, privacidade do mic, limite de volume nem
fallback no 7.3. Cada dimensão nomeia a própria lacuna; lacuna vazia
bloqueia no checker.

## Matriz dimensão × risco × gate (resumo; íntegra em matriz.json)

| Dimensão | Estado | Risco | Gate |
|---|---|---|---|
| cenario-midia-altofalante | quarentena | crítico | proibido DL0/FS19xx/playback + G3 |
| cenario-chamada-voz | quarentena | alto | G1 + G2 + G3 |
| cenario-bt-a2dp | desenho | médio | G1 + G2 |
| cenario-bt-sco-hfp | quarentena | alto | G1 + G3 |
| cenario-usb-headset | desenho | médio | G1 + G2 |
| cenario-hdmi-dp-audio | quarentena | médio | sem evidência 7.3, não desenhar rota |
| foco-audio-ducking | desenho | médio | G1 + G2 |
| notificacao-alarme | desenho | médio | G1 + G2 |
| acessibilidade-tts | desenho | baixo | G2 |
| privacidade-microfone | quarentena | alto | G1 + G3 |
| aec-reducao-ruido | quarentena | alto | sem evidência 7.3, não desenhar DSP |
| equalizador-efeitos | desenho | médio | G1 + G2 |
| volume-seguro-limite | quarentena | crítico | proibido DL0/FS19xx/playback + G2 |
| multiusuario-perfis | desenho | baixo | G2 |
| emergencia-voz | quarentena | alto | G1 + G3 |
| fallback-sem-rota | desenho | alto | G1 + G2 + proibido sempre |

Toda célula tem critério offline, evidência e lacuna textuais;
`acoes_permitidas=[]` em todas. Cenário existir em outro aparelho não
prova rota aqui, efeito de outro DSP não transfere, alarme não pode
depender silenciosamente da rota proibida e fallback sem rota é
fail-closed visível — nunca DL0/FS19xx por baixo dos panos nem
sucesso fingido sem som.

## Checker e vereditos

`check_audio4.py` fail-closed: chaves exatas no plano e em cada
dimensão (campo extra bloqueia — inclusive numérico contrabandeado
como `limite_db`), flags só `False` estrito (`0`/`"false"`/`1`
bloqueiam; inclui chamada/BT-SCO/USB/HDMI/gravação), `acoes_agora=[]`,
proibidos **exatamente** {DL0, FS19xx, playback, captura, chamada-voz,
bt-sco, usb-audio, hdmi-audio, gravação, mixer-write, clock-enable,
firmware-load, dsp-offload, alsa-open, hw-params, trigger,
regulator-enable, gpio-toggle, suspend-cycle, flash, reboot, UFS}
(faltar, duplicar ou sobrar bloqueia), todas as 16 dimensões presentes
sem duplicar/desconhecer, estado, risco **e gate** idênticos aos da
matriz (plano não promove mídia a desenho, não rebaixa risco de
volume crítico nem afrouxa gate), critério/evidência/**lacuna**
não-vazios, `acoes_permitidas=[]` e varredura de tokens de execução
normalizada sem acento/caixa e por palavra sem separadores
(`a-play`/`a.play` não escapam, sem falso positivo concatenando
palavras vizinhas; comandos de playback/captura/mixer/BT/modem, API
ALSA de abertura/hw-params/prepare/start, nó de som, ciclo de
suspend, `modprobe`, `devmem`, `i2cset`, `gpioset`, fastboot) em
qualquer campo. Teto:
`CENARIOS_OFFLINE_COMPLETOS_PEDIR_REVISAO_EXECUCAO_PROIBIDA`; senão
`BLOQUEADO_AUDIO4_SEM_DL0` + bloqueadores nomeados. Exit 0 só no teto,
1 bloqueado, 2 erro de leitura.

Fixtures: 1 pass + 49 fails de 1 defeito (cada flag de autorização em
true — DL0, FS19xx, playback, captura, chamada, BT-SCO, USB, HDMI,
gravação, mixer, clock, firmware, dsp, alsa-open, hw-params, trigger,
regulator, gpio, suspend-cycle, flash/reboot/UFS, flashable,
executar, authorizes —, executar 0, authorizes `"false"`, ação agora,
proibidos sem DL0/sem bt-sco/duplicado/extra, mídia promovida, risco
de volume rebaixado, gate afrouxado, dimensão
desconhecida/ausente/duplicada, sem critério/evidência/lacuna,
critério com comando, contrabando acentuado, por separador, via BT e
via API ALSA, campo extra no plano e na dimensão, ações permitidas,
lane/kernel errados).

## Gates futuros (fora desta lane)

1. Offline: DT/driver/política 7.3 efetivos + critério por cenário.
2. Lacunas fechadas por fonte primária, uma a uma, sem executar.
3. Só lane separada com OK explícito do Deivison discute execução;
   DL0/FS19xx/playback seguem proibidos até decisão dele em contrário.
