# w3-73-suspend3 (7.3 / rodin MT6899, offline HW0, NAO-FLASHABLE) — sequenciamento/abort/corrida

Owns: `lab/swarm/w3-73-suspend3/**`, `docs/swarm/w3-73-suspend3.md`,
`tests/test_swarm_w3_73_suspend3.py`. Zero HW/flash/reboot/fastboot/
slot/UFS/merge/delete/force. `executar=false`/`authorizes=false` são
invariantes do checker; executar suspend, escrever estado de energia,
wakealarm, contador de wakeup ou wakelock e playback DL0 são proibidos
nesta lane. O teto é pedir revisão — nunca autorização.

## Relação com w1/w6 e não-objetivos

A `w1-73-suspend` inventariou estados (só s2idle plausível por
desenho; deep/shallow/disk não alegados), 9 fontes de wakeup e gates.
A `w6-73-suspend2` cruzou PSCI × wakeup × RTC mt6685 (wakeup órfão
dominante, powerdown rejeitado, sem `rtc0` provado). Esta lane é a
terceira dimensão: **como a sequência se comporta no papel** — ordem
de fases, abort/rollback parcial, freeze/timeout, corrida do contador
de wakeup, wakelocks/blockers, ordem device-PM, noirq, falha isolada
de resume, estatísticas somente-leitura, relógios/alarmtimer,
wakealarm sem escrita e regressão com log sintético rotulado.
Não-objetivos: executar suspend de qualquer tipo, provar deep/SPM,
habilitar fonte de wake, medir latência/consumo ou transformar log
sintético/QEMU/log Android em prova de hardware no rodin 7.3.
Medições (`latencia_suspend_ms`, `latencia_resume_ms`,
`consumo_s2idle_mw`, `taxa_abort_pct`) são `null`; número importado
reprova.

## Fases canônicas (ordem presa no checker)

- Suspend: `prepare → suspend-prepare → freeze-processos →
  suspend-devices → suspend-late → suspend-noirq → enter-estado`.
- Resume: `wake-evento → resume-noirq → resume-early →
  resume-devices → thaw-processos → complete`.
- Abort espelhado: `abort-noirq→resume-noirq`,
  `abort-late→resume-early`, `abort-devices→resume-devices`,
  `abort-freeze→thaw-processos`. Abort que pula thaw/complete, fase
  trocada ou resume sem thaw reprova — rollback parcial é o modo de
  falha crítico desta lane (quarentena, risco crítico).

## Matriz dimensão × estado × risco (íntegra em matriz.json)

| Dimensão | Estado | Risco |
|---|---|---|
| ordem-fases-suspend-resume | desenho | alto |
| abort-rollback-parcial | quarentena | crítico |
| freeze-processos-timeout | desenho | alto |
| wakeup-count-corrida | quarentena | alto |
| wakelock-blocker-inventario | desenho | médio |
| device-pm-ordem-dependencias | desenho | alto |
| noirq-irq-masking | quarentena | alto |
| resume-drivers-falha-isolada | quarentena | alto |
| suspend-stats-leitura-ro | desenho | médio |
| relogio-boottime-alarmtimer | desenho | médio |
| wakealarm-desenho-sem-escrita | quarentena | alto |
| regressao-offline-log-sintetico | desenho | médio |

Toda célula tem critério offline, gate, evidência e lacuna textuais;
`acoes_permitidas=[]` em todas. Estado/risco são presos à matriz: o
plano não promove abort a desenho nem rebaixa o risco crítico.

## Parser somente-leitura de suspend_stats

`parse_suspend_stats`: pares `chave=valor` das chaves conhecidas
(`success`, `fail`, `failed_*`, `last_failed_dev/errno/step`). Texto
vazio = tudo `null` (desconhecido, nunca zero inventado);
`last_failed_dev` vazio = `null`; contador negativo, chave
desconhecida/duplicada, linha sem `=` e errno positivo são erro.
Exemplos sintéticos na matriz são recomputados pelo checker.

## Checker e vereditos

`check_suspend3.py` fail-closed: chaves exatas no topo e em cada
dimensão (campo numérico extra bloqueia), flags só `False` estrito
(`0`/`"false"` bloqueiam), `hw=0`, `acoes_agora=[]`, proibidos ⊇
{flash, reboot, fastboot, slot-switch, ufs-write, rtcwake,
write-sys-power-state, write-wakealarm, write-wakeup-count,
wakelock-write, suspend-execute, dl0-playback, devmem, i2cset,
modprobe} sem duplicar, fases nas três ordens canônicas exatas,
medições exatamente as 4 chaves `null`, 12 dimensões sem
duplicar/desconhecer com estado/risco presos, critério/gate/
evidência/lacuna não-vazios, exemplos de parser recomputados e
varredura anti-contrabando normalizada sem acento/caixa em texto
livre. Teto:
`SEQUENCIAMENTO_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`;
senão `BLOQUEADO_SUSPEND3_SEM_EXECUCAO` + bloqueadores nomeados.
Exit 0 só no teto, 1 bloqueado/ilegível.

Fixtures: 1 pass + 32 fails de 1 defeito (≥12): flags
true/`"false"`/0, flashable, ação agora, proibidos sem
rtcwake/write-state/duplicado, fases trocadas/sem thaw, abort sem
espelho, abort promovido, risco rebaixado, dimensão
desconhecida/ausente/duplicada, sem gate/evidência/lacuna/critério,
critério com comando, contrabando acentuado, campo extra no topo e
na dimensão, ações permitidas, medição inventada, parser esperado
inventado/poucos exemplos, lane/kernel errados, hw=1.

## Gates futuros (fora desta lane)

1. Offline: fonte 7.3 efetiva + critérios declarados por dimensão.
2. Lacunas fechadas por fonte primária, uma a uma, sem executar.
3. Só lane separada com OK explícito do Deivison discute qualquer
   leitura no aparelho ou execução; escrita de estado/wakealarm/
   contador/wakelock segue proibida até decisão dele em contrário.

Sem push nesta lane.
