# w7-73-suspend7 — política userspace de suspend (7.3 rodin/MT6899)

**NAO-FLASHABLE, HW=0, offline.** Suspend não executado, `rtcwake`
proibido, `authorizes=false`/`executar=false` invariantes. Teto é
pedir revisão — nunca autorização. Sem push nesta lane.

Owns: `lab/swarm/w7-73-suspend7/**`, `docs/swarm/w7-73-suspend7.md`,
`tests/test_swarm_w7_73_suspend7.py`. Módulos únicos `suspend7_*`.

## Eixo novo vs suspend anteriores

w1 inventariou estados/fontes de wakeup/gates; w6/w37/w38 cruzaram
PSCI/estado × wakeup × RTC mt6685; w3 sequenciou fases/abort/rollback.
Nenhuma tratou a **camada de decisão userspace**: quem pede suspend,
quem inibe, e quando suspender é a política errada. É este eixo:
gatilho × inibidor × estado pedido, limiares de bateria com
histerese, parsers somente-leitura de `logind.conf` e da lista de
inibidores. Mecanismo (SPM/deep/fonte de wake) segue herdado e
não provado: `mem_sleep=[s2idle]` sem deep/rtc0, medições `null`.

## Matriz 8×4×3=96 (recomputada célula a célula)

Gatilhos: tampa-fechada, tecla-power, idle-timeout, bateria-baixa,
bateria-critica, termica-alta, carregador-removido, chamada-modem.
Inibidores: nenhum, block-logind, delay-logind, wakelock-kernel.
Estados: s2idle-desenho, deep-hipotetico, disk-hipotetico.
Precedência: inibidor-block > inibidor-delay > térmica > crítica >
sem-deep/disk-sem-resume > desenho-s2idle.

| veredito | células |
|---|---:|
| bloqueado-inibidor-block | 48 |
| adiado-inibidor-delay | 24 |
| desenho-s2idle-sem-autorizacao | 6 |
| bloqueado-sem-deep | 6 |
| bloqueado-disk-sem-resume | 6 |
| bloqueado-critica-exige-desligar-desenho | 3 |
| bloqueado-termica-nao-suspende | 3 |

Leituras que a matriz força:

1. **Inibidor domina (72/96).** Com block/wakelock ou delay, o
   gatilho e o estado são irrelevantes — política userspace mal
   auditada (inibidor esquecido de um download/chamada) explica
   "não suspende" sem nenhum defeito de kernel.
2. **Inibidor mascara emergência (achado).** Pela precedência,
   block/delay vencem térmica-alta e bateria-crítica: um inibidor
   comum adiando a resposta a superaquecimento/bateria morrendo é
   o modo de falha crítico desta camada. Política real precisaria
   de override de emergência desenhado — não existe aqui, e o
   checker não o inventa.
3. **Térmica e crítica não suspendem.** Suspend não dissipa calor
   nem salva bateria crítica (drena até morrer e perde estado);
   desenho certo é throttle/desligar/hibernar, fora desta lane.
4. **Desenho s2idle é estreito (6/96):** só gatilhos benignos, sem
   inibidor, em s2idle — e mesmo assim
   `faltam=[inventario-ro-rodin, ok-explicito]`.

## Limiares e parsers (desenho, não aplicado/medido)

Limiares `critica=5% < baixa=15%`, histerese 3%: sair de
baixa/crítica exige passar limiar+histerese, senão o gauge oscila
suspend/resume a cada leitura. Checker reprova ordem invertida,
histerese 0, bool/float/str e `aplicado/medido` diferentes de
`false` estrito. Parsers RO: `logind.conf` vazio = tudo `null`
(default nunca inventado), duplicata/chave/valor desconhecidos =
erro; inibidores `quem:oque:block|delay`, duplicata/modo inválido
= erro. Exemplos sintéticos rotulados são recomputados.

## Checker e fixtures

`suspend7_checker.py` fail-closed: chaves exatas no topo/célula,
flags só `False` estrito (`0`/`"false"` bloqueiam), `hw=0` (bool
bloqueia), `acoes_agora=[]`, proibidos ⊇ 18 itens incl. `rtcwake`,
`systemctl-suspend`, `logind-config-write`, medições `null`,
96 células sem buraco/duplicata com veredito/`faltam` recomputados,
contrabando normalizado sem acento/caixa em texto livre.
Teto `POLITICA_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA`
(exit 0); senão `BLOQUEADO_SUSPEND7_SEM_EXECUCAO` (exit 1).
Fixtures: 1 pass + 26 fail de 1 defeito. Testes ≥12 PASS.

Gates futuros (fora desta lane): inventário RO de inibidores/logind
no rodin, desenho de override de emergência, e só lane separada
com OK explícito do Deivison discute qualquer execução.
