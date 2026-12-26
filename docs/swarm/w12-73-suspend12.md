# w12-73-suspend12 — segurança do estado suspenso (7.3 rodin/MT6899)

**NAO-FLASHABLE, HW=0, offline.** Suspend nunca executado, `rtcwake`
proibido, `authorizes=false`/`executar=false` invariantes. Teto é
pedir revisão — nunca autorização. Sem push nesta lane.

Owns: `lab/swarm/w12-73-suspend12/**`, `docs/swarm/w12-73-suspend12.md`,
`tests/test_swarm_w12_73_suspend12.py`. Módulos únicos `suspend12_*`.

## Eixo novo vs suspend anteriores

w1 inventariou estados/fontes de wakeup/gates; w3 sequenciou
fases/abort/rollback; w7 tratou política userspace (gatilho ×
inibidor). Nenhuma tratou o **modelo de ameaça do estado suspenso**:
o que um aparelho suspenso expõe e quem pode acordá-lo sem o dono.
É este eixo — desenho apenas, mecanismo herdado e não provado
(só s2idle plausível; deep/disk bloqueados; medições `null`).

## Matriz 3 estados × 8 superfícies = 24 (recomputada)

Estados: s2idle-desenho, deep-hipotetico, disk-hipotetico.
Superfícies (severidade presa no checker): ram-viva-chaves,
dma-periferico e desbloqueio-pos-resume (crítico); wake-modem-sem-auth,
wake-conninfra-sem-auth e tela-conteudo-exposto (alto);
rtc-wake-programavel e log-resume-vazamento (médio).

| veredito | células |
|---|---:|
| desenho-s2idle-sem-autorizacao | 8 |
| bloqueado-sem-deep-provado | 8 |
| bloqueado-disk-sem-resume-provado | 8 |

Leituras que a matriz força:

1. **s2idle não é "desligado seguro".** RAM viva mantém chaves de
   disco/sessão; alegar proteção equivalente a desligado reprova.
   Cold-boot e DMA são superfícies críticas mesmo no único estado
   plausível por desenho.
2. **Wake não é consentimento.** Modem/conninfra/RTC acordam sem
   autenticação do dono; resume que cai em tela desbloqueada ou
   reexpondo conteúdo antes do lock é o modo de falha crítico.
   Desenho exige lock antes de mostrar e reautenticação.
3. **Disk seria o estado seguro, e é o menos provado.** Chave de
   retomada e resume de disk não desenhados/provados bloqueiam as
   8 células — segurança não promove estado sem prova.
4. **Log também vaza.** Log de resume com SSID/número/localização
   exige redação desenhada; observabilidade sem redação é exposição.

Toda célula: `acoes_permitidas=[]`, mitigação de desenho textual,
`faltam` exato incluindo `ok-explicito`. Severidade não pode ser
rebaixada no plano (checker prende superfície→severidade).

## Parser somente-leitura de mitigações declaradas

`parse_mitigacoes`: linhas `superficie:mitigacao`; vazio = `None`
(desconhecido, nunca "sem risco" inventado); superfície
desconhecida, duplicata, linha sem separador único e mitigação
vazia são erro. Exemplos sintéticos rotulados recomputados.

## Checker e fixtures

`suspend12_checker.py` fail-closed: chaves exatas topo/célula,
flags só `False` estrito (`0`/`"false"` bloqueiam), `hw=0` (bool
bloqueia), `acoes_agora=[]`, proibidos ⊇ 18 itens incl. `rtcwake`,
`systemctl-suspend`, `hibernate-execute`, medições `null`, 24
células sem buraco/duplicata com veredito/`faltam`/severidade
recomputados, contrabando normalizado sem acento/caixa em texto
livre. Teto
`SEGURANCA_SUSPEND_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA`
(exit 0); senão `BLOQUEADO_SUSPEND12_SEM_EXECUCAO` (exit 1).
Fixtures: 1 pass + 24 fail de 1 defeito.

Gates futuros (fora desta lane): inventário RO de lock/wake no
rodin, desenho de lock-antes-de-mostrar auditado, e só lane
separada com OK explícito do Deivison discute qualquer execução.
