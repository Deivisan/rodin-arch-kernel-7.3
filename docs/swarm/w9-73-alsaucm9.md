# w9-73-alsaucm9 (7.3, offline HW0, NAO-FLASHABLE) — UCM verb/use-case, rotas null

Owns: `lab/swarm/w9-73-alsaucm9/**`, `docs/swarm/w9-73-alsaucm9.md`,
`tests/test_swarm_w9_73_alsaucm9.py`. Zero HW/flash/reboot/UFS/merge/delete/
force/push nesta lane (staging). **DL0/FS19xx e DL1 em quarentena crítica**
(playback DL0/FS19xx já derrubou o aparelho; DL1 não é rota de fuga nem
teste menor); aplicar UCM, enable-sequence, mixer-write, playback, captura,
chamada de voz, BT SCO, USB/HDMI-audio, gravação, clock/regulator/gpio,
firmware/blob-load, bypass de assinatura, forjar evidência, dsp-offload,
alsa-open, hw-params, trigger e suspend-cycle também não são autorizados —
`executar=false`/`authorizes=false`/`prova_hw=0` são invariantes do
checker, e o teto é pedir revisão.

## Eixo novo e relação com w1–w6

A `w1-73-audio` inventariou superfícies, a `w2-73-audio2` critérios de
integração (UCM apareceu só como uma linha `ucm-alsa-conf` na matriz), a
`w3-73-audio3` regressão/contenção, a `w4-73-audio4` cenários/política de
rota, a `w5-73-audio5` proveniência e a `w6-73-audio6` modelo formal.
Esta lane audita a dimensão que nenhuma delas desenhou: **o desenho ALSA
UCM em si** — quais verbos (use-cases), dispositivos e modificadores
existiriam no papel para o rodin/MT6899, e a prova offline de que
**nenhum deles resolve rota**: toda rota é `null`, todo PCM é `null`,
toda enable/disable-sequence é `[]` e todo controle de mixer é `[]`.
Rota null honesta vale mais que rota inventada: um arquivo UCM "completo"
copiado de outro aparelho apontaria HiFi/Speaker para DL0/DL1, exatamente
as rotas proibidas. Não-objetivos: escrever `.conf` UCM instalável,
nomear card/dir do 7.3 sem fonte, preencher sequência "provável",
tratar verbo de outro SoC como evidência ou deixar o desenho virar
autorização ("o UCM está pronto, é só aplicar" é mixer-write disfarçado).

## Evidência base (6.6 — não transfere prova p/ 7.3)

Das lanes anteriores: card `mt6899mt6368` no snapshot 6.6; Playback_1
`playback0→DL0`, Playback_12 `playback1→DL1`, Capture_7 `capture2→UL2`;
`spk-i2s` I2S_OUT0/IN0 com backend associando FS19xx; `mt6368codec`/
`accdet`, `mt6368_vaud18` disabled/0 users; ganho/firmware/proteção do
FS19xx não provados. Consequência para o UCM: as únicas rotas de mídia
conhecidas terminam em DL0 ou DL1 — logo HiFi não tem rota honesta para
declarar, e VoiceCall/VoiceCallIP/PlayMusic herdam a quarentena. Nome de
card, diretório conf e arquivo UCM do 7.3 são `null` no contrato: o nome
6.6 fica registrado só como snapshot, nunca como identidade 7.3.

## Matriz verbo/dispositivo × estado × gate (íntegra em alsaucm9_contrato.json)

| Item | Estado | Risco | Rota/PCM/sequência |
|---|---|---|---|
| verbo HiFi | desenho | alto | null / null / [] |
| verbo VoiceCall | quarentena | crítico | null / null / [] |
| verbo VoiceCallIP | quarentena | alto | null / null / [] |
| verbo Record | desenho | médio | null / null / [] |
| disp. Speaker | quarentena | crítico | null / null / controles [] |
| disp. Earpiece | quarentena | alto | null / null / controles [] |
| disp. Headphones | desenho | alto | null / null / controles [] |
| disp. MainMic | desenho | médio | null / null / controles [] |
| disp. HeadsetMic | desenho | médio | null / null / controles [] |
| disp. Bluetooth | quarentena | alto | null / null / controles [] |
| mod. PlayMusic | quarentena | crítico | null / [] |
| mod. CaptureVoice | desenho | médio | null / [] |
| rota dl0-fs19xx | quarentena | crítico | null (proibida sempre) |
| rota dl1 | quarentena | crítico | null (proibida sempre) |

Toda célula tem critério, evidência e lacuna textuais distintos entre si.
Gate de saída de qualquer item desenhado: G1 fonte primária 7.3 do card +
G2 rota provada fora de DL0/DL1 (captura: mic/ganho/vaud18 identificados)
+ G3 OK explícito do Deivison em lane separada. Item em quarentena não
sai por desenho: DL0/DL1 só saem por decisão dele com causa raiz provada.

## Checker, modelo e vereditos

`alsaucm9_check.py` fail-closed: chaves exatas no topo, card e cada item
(campo extra bloqueia, inclusive contrabandeado como `timeout_ms`), flags
só `False` estrito (`0`/`"false"`/`1` bloqueiam), `prova_hw=0` inteiro
(bool bloqueia), `acoes_agora=[]`, proibidos **exatamente** {DL0, DL1,
FS19xx, playback, captura, chamada-voz, bt-sco, usb-audio, hdmi-audio,
gravação, mixer-write, ucm-aplicar, ucm-enable-sequence, clock-enable,
firmware-load, blob-load, bypass-assinatura, forjar-evidência,
dsp-offload, alsa-open, hw-params, trigger, regulator-enable,
gpio-toggle, suspend-cycle, flash, reboot, UFS} (faltar/sobrar bloqueia),
card 7.3/conf/arquivo `null` obrigatórios, ids exatos sem
duplicar/desconhecer, estado **e risco** idênticos ao esperado (plano não
promove Speaker/VoiceCall nem rebaixa DL1), rota/PCM `null` e
sequências/controles `[]` em tudo, critério/evidência/lacuna não-vazios
e distintos, dispositivos do verbo dentro do conjunto conhecido e
varredura de tokens de execução normalizada sem acento/caixa e por
palavra (`a.play` e `ámíxer` não escapam; comandos UCM/mixer/playback/
captura, API ALSA, nó de som, `modprobe`, `devmem`, fastboot) em
qualquer string. `alsaucm9_modelo.py` é puro: resolver
(verbo, dispositivo) devolve sempre `None` — inclusive com contrato
adulterado apontando para DL1 ou `dl-0` — e sequência é sempre `[]`.
Teto: `DESENHO_UCM_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`;
senão `BLOQUEADO_ALSAUCM9_SEM_DL0_DL1` + bloqueadores nomeados.
Exit 0 só no teto, 1 bloqueado, 2 erro de leitura.

Fixtures: 32 negativas de 1 defeito (authorizes/executar/flashable,
authorizes string, executar 0, prova_hw 1/bool, kernel 6.6, rótulo
FLASHABLE, ação agora, proibidos sem DL0/sem DL1/extra, card/conf
inventados, HiFi→DL0, HiFi→DL1-fuga, Speaker com PCM inventado, Speaker
promovido, DL1 risco rebaixado, VoiceCall promovido, enable-sequence e
controles preenchidos, verbo ausente/duplicado, dispositivo desconhecido
no verbo, campo extra, lacuna vazia, critério=evidência, contrabando de
comando/separador/acentuado) — todas exit 1. Testes: 15 em
`tests/test_swarm_w9_73_alsaucm9.py` (unittest, sem pytest).

## Gates futuros (fora desta lane)

1. Offline: fonte primária 7.3 do card/DT e de qualquer rota fora de
   DL0/DL1; sem isso o UCM continua desenho com rotas null.
2. Captura: mic/ganho/vaud18 identificados sem escrita antes de qualquer
   sequência CaptureVoice deixar de ser `[]`.
3. Só lane separada com OK explícito do Deivison discute aplicar UCM ou
   executar áudio; DL0/FS19xx/DL1/playback seguem proibidos até decisão
   dele em contrário.
