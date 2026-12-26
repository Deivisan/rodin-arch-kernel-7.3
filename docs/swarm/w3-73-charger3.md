# w3-73-charger3 (7.3, offline HW0, NAO-FLASHABLE) — transições de carga e fault-recovery

Owns: `lab/swarm/w3-73-charger3/**`, `docs/swarm/w3-73-charger3.md`,
`tests/test_swarm_w3_73_charger3.py`. Zero HW/flash/reboot/UFS/merge/delete/
force, sem push nesta lane (staging). **Carga proibida sempre nesta lane**;
pd-request, pps, ilim-write, ichg-write, jeita-bypass, fault-clear e
offmode também não são autorizados aqui — `executar=false`/
`authorizes=false`/`carga_autorizada=false` são invariantes do checker,
e o teto é pedir revisão. Veredito: `NO_GO_LOAD`, `prova_hw=0`.

## Relação com a w1 e não-objetivos

A `w1-73-charger` fundou a lane: 12 gates × 5 evidências (60 células
`ausente`), 12 estados hipotéticos (`permite_carga=false`,
`estado_atual=desconhecido`) e 10 limites com `valor=null`. Esta lane
audita a dimensão seguinte: as **transições entre esses estados** —
pré-condição, critério offline, gate, evidência e lacuna de cada salto,
incluindo latch de fault e recovery — sem repetir a matriz da w1 e sem
promover nada dela. Não-objetivos: ligar carga, enviar PD Request,
ajustar PPS, escrever ILIM/ICHG/AICR, limpar fault, entrar em off-mode,
provocar attach/detach, ou afirmar limiar/corrente/tensão/tempo sem
fonte primária 7.3 nomeada. Número "de costume" (IEOC típico, janela
JEITA de outro aparelho, degrau PPS) é lacuna, não evidência; perfil de
outro aparelho não transfere limiar nem política de retry.

## Evidência base (w1/6.6 — não transfere prova p/ 7.3)

Da w1, gates abertos que travam transições específicas:
`TCPC_SEM_DT_VIRA_DRP` (attach), `PD_SEM_CONTRATO_PROVADO` (contrato
fixo), `PPS_EPR_E_MARKER_DESCONHECIDOS` (PPS), `AICR_MAIOR_QUE_ICHG` +
`BOOL_AUSENTE_APAGA_DEFAULT` (CC→CV), `INIT_SETTING_DESLIGA_ILIM_WDT`
(OCP/WDT), `JEITA_NTC_SEM_PERFIL` (JEITA/thermal),
`VBUS_OVP_OCP_SEM_LOG` (trips), `OFFMODE_SUSPEND_SEM_PROVA` (off-mode).
Isso nomeia o bloqueio — não prova ordem, limiar, tempo nem destino de
nenhuma transição no 7.3. Cada transição nomeia a própria lacuna;
lacuna vazia bloqueia no checker.

## Matriz transição × risco × gate (resumo; íntegra em matriz.json)

| Transição | De → Para | Estado | Risco |
|---|---|---|---|
| attach-cc-detect | sem_cabo → sink_default | quarentena | alto |
| rp-sink-default | sink_default → sink_1a5_ou_3a0 | desenho | alto |
| pd-contrato-fixo | sink_default → pd_contrato_fixo | quarentena | crítico |
| pps-apdo-ajuste | pd_contrato_fixo → pd_pps | quarentena | crítico |
| precharge-para-cc | precharge → cc_cv | desenho | alto |
| cc-para-cv | cc_cv → cc_cv | desenho | alto |
| cv-terminacao-ieoc | cc_cv → terminacao | desenho | médio |
| terminacao-recharge | terminacao → cc_cv | desenho | médio |
| thermal-derate | cc_cv → thermal_throttle | quarentena | alto |
| jeita-derate-suspend | cc_cv → fault_latch | quarentena | crítico |
| vbus-ovp-trip-latch | pd_contrato_fixo → fault_latch | quarentena | crítico |
| ibus-ocp-trip-latch | cc_cv → fault_latch | quarentena | crítico |
| wdt-expire-fault | cc_cv → fault_latch | quarentena | alto |
| detach-descarga-vbus | pd_contrato_fixo → sem_cabo | desenho | alto |
| offmode-entrada-saida | sem_cabo → offmode | quarentena | alto |
| fault-recovery-retry | fault_latch → sink_default | quarentena | crítico |

Toda transição tem pré-condição, critério offline, gate, evidência e
lacuna textuais; `acoes_permitidas=[]` em todas. Invariante de desenho:
**nenhuma transição sai de `fault_latch` direto para carga** — recovery
volta a `sink_default`, nunca a `cc_cv`/`pd_*`; retry sem causa
identificada é proibido no desenho. "Limpar fault para testar", ajustar
PPS "só p/ ver" e escrever ILIM são escrita de HW disfarçada.

## Checker e vereditos

`check_charger3.py` fail-closed: chaves exatas no plano e em cada
transição (campo extra bloqueia — inclusive numérico contrabandeado
como `ichg_ma`), flags só `False` estrito (`0`/`"false"`/`1` bloqueiam),
`acoes_agora=[]`, proibidos ⊇ {carga, pd-request, pps, ilim-write,
ichg-write, jeita-bypass, fault-clear, offmode, flash, reboot, UFS} sem
duplicar, todas as 16 transições presentes sem duplicar/desconhecer,
origem/destino/estado/risco idênticos aos da matriz (plano não inventa
atalho `fault_latch → cc_cv`, não promove quarentena nem rebaixa risco
crítico), pré-condição/critério/gate/evidência/**lacuna** não-vazios,
`acoes_permitidas=[]` e varredura de tokens de execução normalizada sem
acento/caixa (comandos I2C, sysfs de power_supply, `modprobe`, `devmem`,
fastboot) em qualquer campo. Teto:
`TRANSICOES_OFFLINE_COMPLETAS_PEDIR_REVISAO_CARGA_PROIBIDA`; senão
`BLOQUEADO_CHARGER3_SEM_CARGA` + bloqueadores nomeados. Exit 0 só no
teto, 1 bloqueado, 2 erro de leitura.

Fixtures: 1 pass + 34 fails de 1 defeito (executar/authorizes em
true/`"false"`/0, flashable, carga/pd-request/pps/ilim-write/ichg-write/
jeita-bypass/fault-clear/offmode autorizados, ação agora, proibidos sem
carga/duplicado, transição promovida, risco rebaixado, destino
inventado, origem divergente, transição desconhecida/ausente/duplicada,
sem pré-condição/gate/evidência/lacuna/critério, critério com comando,
contrabando acentuado, campo extra no plano e na transição, ações
permitidas, lane/kernel errados).

```bash
python3 -B lab/swarm/w3-73-charger3/check_charger3.py lab/swarm/w3-73-charger3/fixtures/pass-transicoes-offline.json
python3 -B -m unittest tests/test_swarm_w3_73_charger3.py -v
bash lab/swarm/w3-73-charger3/run.sh
```

## Gates futuros (fora desta lane)

1. Offline: fonte/DT 7.3 efetivos de charger+TCPC, critérios declarados
   por transição e limites da w1 saindo de `valor=null` só com fonte.
2. Lacunas fechadas por fonte primária/log PD, uma a uma, sem executar.
3. Só lane separada com OK explícito do Deivison discute qualquer HW;
   carga segue proibida até decisão dele em contrário.
