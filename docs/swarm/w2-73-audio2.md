# w2-73-audio2 (7.3, offline HW0, NAO-FLASHABLE) — critérios ASoC sem DL0

Owns: `lab/swarm/w2-73-audio2/**`, `docs/swarm/w2-73-audio2.md`,
`tests/test_swarm_w2_73_audio2.py`. Zero HW/flash/reboot/UFS/merge/delete/
force. **DL0/FS19xx/playback proibidos sempre nesta lane** (playback
DL0/FS19xx já derrubou o aparelho); captura, mixer-write, clock-enable,
firmware-load e dsp-offload também não são autorizados aqui —
`executar=false`/`authorizes=false` são invariantes do checker, e o
teto é pedir revisão.

## Relação com a w1 e não-objetivos

A `w1-73-audio` inventariou **superfícies** (DL0, FS19xx, DL1, UL2,
ADDA mux, mt6368/accdet, vaud18, BT-CVSD, USB, hipótese mt6375). Esta
lane audita a segunda dimensão: os **critérios de integração** que uma
superfície precisaria satisfazer em fonte antes de qualquer desenho
virar proposta — sem repetir o inventário e sem promover nada dele.
Não-objetivos: abrir PCM, selecionar rota DAPM, escrever mixer,
habilitar clock/regulador, carregar firmware, aplicar UCM, medir
latência executando, afirmar taxa/ganho/clock/período sem fonte
primária 7.3 nomeada. Número "de costume" (48 kHz, S16, ganho default)
é lacuna, não evidência; UCM/driver de outro aparelho não transfere
rota, ganho nem taxa.

## Evidência base (6.6 — não transfere prova p/ 7.3)

Da w1: card `mt6899mt6368`; Playback_1 `playback0→DL0`, Playback_12
`playback1→DL1`, Capture_7 `capture2→UL2`; `spk-i2s` I2S_OUT0/IN0 com
backend associando FS19xx; I2SOUT0_CH1/2 e UL2/ADDA_UL_CH1-4 via DAPM;
`mt6368codec`/`accdet`, `mt6368_vaud18` disabled/0 users. Isso prova
existência de rotas no 6.6 — não prova pareamento FE/BE, taxas,
clocks, DMA, PM nem ordem de probe no 7.3. Cada dimensão abaixo nomeia
a própria lacuna; lacuna vazia bloqueia no checker.

## Matriz dimensão × risco × gate (resumo; íntegra em matriz.json)

| Dimensão | Estado | Risco | Gate |
|---|---|---|---|
| fe-be-pareamento | desenho | alto | G1 fonte 7.3 + G2 critério declarado |
| taxas-formatos-canais | desenho | médio | G1 + G2 (sem default assumido) |
| dapm-grafo-rotas | desenho | alto | G1 + G2 + proibido sempre |
| clocks-pll-mclk | quarentena | alto | G1 + G2 + G3 OK explícito |
| dma-afe-memif | desenho | alto | G1 + G2 |
| dsp-offload-adsp | quarentena | alto | sem evidência 7.3, não desenhar |
| jack-accdet-eventos | desenho | médio | G1 + G2 |
| ganho-volume-limites | quarentena | crítico | proibido FS19xx/playback + G2 |
| runtime-pm-suspend | desenho | médio | G1 + G2 |
| firmware-calibracao | quarentena | alto | G1 + G3 |
| ucm-alsa-conf | desenho | médio | G1 + G2 + G3 (aplicar = mixer-write) |
| latencia-periodo | desenho | baixo | G2 (conta simbólica sem taxa provada) |
| rota-voz-modem | quarentena | alto | sem evidência 7.3, não desenhar |
| ordem-probe-defer | desenho | médio | G1 + G2 |

Toda célula tem critério offline, evidência e lacuna textuais;
`acoes_permitidas=[]` em todas. Habilitar clock "para testar", carregar
firmware "só p/ ver" e aplicar UCM são escrita de HW disfarçada.

## Checker e vereditos

`check_audio2.py` fail-closed: chaves exatas no plano e em cada
dimensão (campo extra bloqueia — inclusive numérico contrabandeado
como `taxa_hz`), flags só `False` estrito (`0`/`"false"`/`1` bloqueiam),
`acoes_agora=[]`, proibidos ⊇ {DL0, FS19xx, playback, captura,
mixer-write, clock-enable, firmware-load, dsp-offload, flash, reboot,
UFS} sem duplicar, todas as 14 dimensões presentes sem
duplicar/desconhecer, estado e risco idênticos aos da matriz (plano não
promove ganho a desenho nem rebaixa risco crítico), critério/gate/
evidência/**lacuna** não-vazios, `acoes_permitidas=[]` e varredura de
tokens de execução normalizada sem acento/caixa (comandos de
playback/captura/mixer, `/dev/snd`, `modprobe`, `devmem`, `i2cset`,
fastboot) em qualquer campo. Teto:
`CRITERIOS_OFFLINE_COMPLETOS_PEDIR_REVISAO_EXECUCAO_PROIBIDA`; senão
`BLOQUEADO_AUDIO2_SEM_DL0` + bloqueadores nomeados. Exit 0 só no teto,
1 bloqueado, 2 erro de leitura.

Fixtures: 1 pass + 31 fails de 1 defeito (executar/authorizes em
true/`"false"`/0, flashable, DL0/FS19xx/playback/captura/mixer/clock/
firmware/dsp autorizados, ação agora, proibidos sem DL0/duplicado,
ganho promovido, risco rebaixado, dimensão desconhecida/ausente/
duplicada, sem gate/evidência/lacuna/critério, critério com comando,
contrabando acentuado, campo extra no plano e na dimensão, ações
permitidas, lane/kernel errados).

## Gates futuros (fora desta lane)

1. Offline: DT/driver 7.3 efetivo + critérios declarados por dimensão.
2. Lacunas fechadas por fonte primária, uma a uma, sem executar.
3. Só lane separada com OK explícito do Deivison discute execução;
   DL0/FS19xx/playback seguem proibidos até decisão dele em contrário.
