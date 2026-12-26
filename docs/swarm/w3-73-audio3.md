# w3-73-audio3 (7.3, offline HW0, NAO-FLASHABLE) — regressão/contenção sem DL0

Owns: `lab/swarm/w3-73-audio3/**`, `docs/swarm/w3-73-audio3.md`,
`tests/test_swarm_w3_73_audio3.py`. Zero HW/flash/reboot/UFS/merge/delete/
force. **DL0/FS19xx/playback proibidos sempre nesta lane** (playback
DL0/FS19xx já derrubou o aparelho); captura, mixer-write, clock-enable,
firmware-load, dsp-offload, alsa-open, hw-params, trigger,
regulator-enable, gpio-toggle e suspend-cycle também não são
autorizados aqui — `executar=false`/`authorizes=false` são invariantes
do checker, e o teto é pedir revisão.

## Relação com w1/w2 e não-objetivos

A `w1-73-audio` inventariou **superfícies** (DL0, FS19xx, DL1, UL2,
ADDA mux, mt6368/accdet, vaud18, BT-CVSD, USB, hipótese mt6375) e a
`w2-73-audio2` os **critérios de integração** (FE/BE, taxas/formatos,
DAPM, clocks, DMA/AFE, DSP, jack, ganho, PM, firmware, UCM, latência,
voz, probe). Esta lane audita a terceira dimensão:
**regressão/contenção/compatibilidade** — o que acontece quando algo
dá errado, concorre, desconecta, suspende ou falha no meio, e se a
superfície ABI/binding/Kconfig sustenta o desenho — sem repetir
inventário nem critérios e sem promover nada deles.
Não-objetivos: abrir PCM, configurar hw-params, disparar trigger,
energizar amp/regulador, alternar GPIO, ciclar suspend, provocar xrun,
desconectar dispositivo, afrouxar permissão, restaurar calibração ou
afirmar limiar térmico/período/tempo de power-up sem fonte primária
7.3 nomeada. "Recuperar de xrun", "só abrir p/ ver" e "só ciclar
suspend" são execução disfarçada.

## Evidência base (6.6 — não transfere prova p/ 7.3)

Da w1/w2: card `mt6899mt6368`; Playback_1 `playback0→DL0`,
Playback_12 `playback1→DL1`, Capture_7 `capture2→UL2`; `spk-i2s`
I2S_OUT0/IN0 com backend associando FS19xx; `mt6368codec`/`accdet`,
`mt6368_vaud18` disabled/0 users; ganho/firmware/proteção do FS19xx
não provados. Isso não prova concorrência, xrun, hotplug, corrida PM,
rollback, ABI nem proteção térmica no 7.3. Cada dimensão nomeia a
própria lacuna; lacuna vazia bloqueia no checker.

## Matriz dimensão × risco × gate (resumo; íntegra em matriz.json)

| Dimensão | Estado | Risco | Gate |
|---|---|---|---|
| concorrencia-multistream | desenho | alto | G1 fonte 7.3 + G2 critério declarado |
| xrun-recuperacao | desenho | alto | G1 + G2 + proibido sempre |
| timestamp-sincronia | desenho | médio | G1 + G2 |
| mmap-fronteira-periodo | desenho | alto | G1 + G2 |
| hotplug-desconexao | desenho | médio | G1 + G2 |
| suspend-resume-corrida | quarentena | alto | G1 + G2 + G3 OK explícito |
| rollback-probe-parcial | desenho | alto | G1 + G2 |
| permissao-abi-userspace | desenho | médio | G1 + G2 |
| compat-ioctl-alsa | desenho | médio | G1 + G2 |
| observabilidade-trace | desenho | baixo | G2 |
| sequencia-energia-amp | quarentena | crítico | proibido FS19xx/playback + G3 |
| protecao-termica-amp | quarentena | crítico | proibido FS19xx/playback + G2 |
| calibracao-persistencia | quarentena | alto | G1 + G3 |
| compress-vs-pcm | quarentena | alto | sem evidência 7.3, não desenhar |
| dt-binding-schema | desenho | médio | G1 + G2 |
| kconfig-dependencias | desenho | baixo | G1 + G2 |

Toda célula tem critério offline, evidência e lacuna textuais;
`acoes_permitidas=[]` em todas. Símbolo Kconfig ligado não prova
probe, ioctl existir não prova semântica, log não prova rota e
calibração de outro kernel/aparelho não transfere.

## Checker e vereditos

`check_audio3.py` fail-closed: chaves exatas no plano e em cada
dimensão (campo extra bloqueia — inclusive numérico contrabandeado
como `limiar_c`), flags só `False` estrito (`0`/`"false"`/`1`
bloqueiam), `acoes_agora=[]`, proibidos ⊇ {DL0, FS19xx, playback,
captura, mixer-write, clock-enable, firmware-load, dsp-offload,
alsa-open, hw-params, trigger, regulator-enable, gpio-toggle,
suspend-cycle, flash, reboot, UFS} sem duplicar, todas as 16
dimensões presentes sem duplicar/desconhecer, estado e risco idênticos
aos da matriz (plano não promove sequência de energia a desenho nem
rebaixa risco térmico crítico), critério/gate/evidência/**lacuna**
não-vazios, `acoes_permitidas=[]` e varredura de tokens de execução
normalizada sem acento/caixa (comandos de playback/captura/mixer,
API ALSA de abertura/hw-params/prepare/start, nó de som, ciclo de
suspend, `modprobe`, `devmem`, `i2cset`, `gpioset`, fastboot) em
qualquer campo. Teto:
`REGRESSAO_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA`; senão
`BLOQUEADO_AUDIO3_SEM_DL0` + bloqueadores nomeados. Exit 0 só no teto,
1 bloqueado, 2 erro de leitura.

Fixtures: 1 pass + 40 fails de 1 defeito (executar/authorizes em
true/`"false"`/0, flashable, cada flag de autorização — DL0, FS19xx,
playback, captura, mixer, clock, firmware, dsp, alsa-open, hw-params,
trigger, regulator, gpio, suspend-cycle, flash/reboot/UFS —, ação
agora, proibidos sem DL0/sem trigger/duplicado, energia promovida,
risco térmico rebaixado, dimensão desconhecida/ausente/duplicada, sem
gate/evidência/lacuna/critério, critério com comando, contrabando
acentuado e via API ALSA, campo extra no plano e na dimensão, ações
permitidas, lane/kernel errados).

## Gates futuros (fora desta lane)

1. Offline: DT/driver 7.3 efetivo + critérios de regressão por dimensão.
2. Lacunas fechadas por fonte primária, uma a uma, sem executar.
3. Só lane separada com OK explícito do Deivison discute execução;
   DL0/FS19xx/playback seguem proibidos até decisão dele em contrário.
