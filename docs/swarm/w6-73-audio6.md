# w6-73-audio6 (7.3, offline HW0, NAO-FLASHABLE) — modelo formal sem DL0/DL1

Owns: `lab/swarm/w6-73-audio6/**`, `docs/swarm/w6-73-audio6.md`,
`tests/test_swarm_w6_73_audio6.py`. Zero HW/flash/reboot/UFS/merge/delete/
force. **DL0/FS19xx e DL1 em quarentena crítica nesta lane** (playback
DL0/FS19xx já derrubou o aparelho; trocar DL0 por DL1 não é saída, não
é transição de fuga nem teste menor); captura, chamada de voz, BT SCO,
USB-audio, HDMI-audio, gravação, mixer-write, clock-enable,
firmware-load, blob-load, bypass de assinatura, forjar evidência,
forjar contraexemplo, afrouxar invariante, promover estado proibido,
assumir transição sem fonte, dsp-offload, alsa-open, hw-params,
trigger, regulator-enable, gpio-toggle e suspend-cycle também não são
autorizados aqui — `executar=false`/`authorizes=false` são invariantes
do checker, e o teto é pedir revisão.

## Relação com w1–w5 e não-objetivos

A `w1-73-audio` inventariou **superfícies** (DL0, FS19xx, DL1, UL2,
ADDA mux, mt6368/accdet, vaud18, BT-CVSD, USB, hipótese mt6375), a
`w2-73-audio2` os **critérios de integração** (FE/BE, taxas/formatos,
DAPM, clocks, DMA/AFE, DSP, jack, ganho, PM, firmware, UCM, latência,
voz, probe), a `w3-73-audio3` **regressão/contenção** (concorrência,
xrun, hotplug, corrida PM, rollback, ABI, energia, térmica,
calibração, binding, Kconfig), a `w4-73-audio4` **cenários/política de
rota** (mídia, chamada, BT, USB, HDMI/DP, foco, alarme, privacidade,
AEC, efeitos, volume seguro, fallback) e a `w5-73-audio5`
**proveniência/auditabilidade** (fonte primária, hash/versão, licença e
assinatura de blob, divergência vendor × upstream, rastreio
patch→evidência, SBOM, ADR, expiração, conflito de fontes). Esta lane
audita a sexta dimensão, eixo novo: **verificação formal em papel** —
quais estados existem, quais transições são admissíveis, quais
invariantes valem em todo estado alcançável e o que um contraexemplo
teria de mostrar — sem repetir inventário, critérios, regressão,
cenários nem proveniência, e sem promover nada deles. Não-objetivos:
executar transição alguma, abrir PCM, selecionar rota, carregar
firmware/blob, afirmar duração/período/limiar sem fonte primária 7.3
nomeada, tratar semelhança de nome de rota 6.6↔7.3 como refinamento ou
deixar propriedade de vivacidade afrouxar invariante de segurança.
"É só um estado a mais no modelo, testa no aparelho" e "o modelo prova,
pode tocar" são execução/forja disfarçada: modelo completo no papel
nunca autoriza playback.

## Evidência base (6.6 — não transfere prova p/ 7.3)

Da w1–w5: card `mt6899mt6368`; Playback_1 `playback0→DL0`, Playback_12
`playback1→DL1`, Capture_7 `capture2→UL2`; `spk-i2s` I2S_OUT0/IN0 com
backend associando FS19xx; `mt6368codec`/`accdet`, `mt6368_vaud18`
disabled/0 users; ganho/firmware/proteção do FS19xx não provados. Isso
não prova conjunto de estados, arestas, invariantes, fairness,
composição nem refinamento no 7.3 — e o snapshot 6.6 não é grafo 7.3.
Cada dimensão nomeia a própria lacuna; lacuna vazia bloqueia no checker.

## Matriz dimensão × risco × gate (resumo; íntegra em matriz.json)

| Dimensão | Estado | Risco | Gate |
|---|---|---|---|
| dl0-fs19xx-estado-proibido-absorvente | quarentena | crítico | proibido sempre DL0/FS19xx/playback + G3 |
| dl1-estado-proibido-absorvente | quarentena | crítico | proibido sempre DL1/playback + G3 |
| estados-card-ciclo-vida | desenho | alto | G1 fonte 7.3 + G2 critério declarado |
| transicoes-stream-ciclo-vida | desenho | alto | G1 + G2 |
| invariante-dapm-energia | desenho | alto | G1 + G2 |
| invariante-exclusao-mutua-fe-be | desenho | alto | G1 + G2 |
| alcancabilidade-estados-mortos | desenho | médio | G1 + G2 |
| deadlock-livelock-fairness | desenho | alto | G1 + G2 |
| composicao-fe-be-codec | desenho | alto | G1 + G2 |
| refinamento-66-para-73 | desenho | alto | G1 + G2 |
| contraexemplo-minimo-reproduzivel | desenho | médio | G1 + G2 |
| nao-determinismo-ambiente | desenho | médio | G1 + G2 |
| tempo-simbolico-timeout | desenho | médio | G1 + G2 |
| estado-erro-fail-closed | desenho | alto | G1 + G2 |
| abstracao-dsp-firmware-caixa-preta | quarentena | alto | G1 + G3 |
| seguranca-vs-vivacidade | desenho | médio | G2 |

Toda célula tem critério offline, evidência e lacuna textuais e
distintos entre si; `acoes_permitidas=[]` em todas. Estado proibido é
absorvente e inalcançável no modelo admissível, erro nunca transiciona
para DL0/DL1 nem para sucesso fingido, propriedade de componente não
transfere para a composição sem contrato de interface, contraexemplo
forjado não é evidência e tempo só entra simbolicamente até haver fonte
primária de constante alguma.

## Checker e vereditos

`audio6_checker.py` fail-closed: integridade da própria matriz conferida
antes do plano (matriz adulterada bloqueia qualquer plano), chaves
exatas no plano e em cada dimensão (campo extra bloqueia — inclusive
contrabandeado como `timeout_ms`), flags só `False` estrito
(`0`/`"false"`/`1` bloqueiam; inclui DL1, forjar-contraexemplo,
afrouxar-invariante, promover-estado-proibido e
assumir-transicao-sem-fonte), `acoes_agora=[]`, proibidos
**exatamente** {DL0, DL1, FS19xx, playback, captura, chamada-voz,
bt-sco, usb-audio, hdmi-audio, gravação, mixer-write, clock-enable,
firmware-load, blob-load, bypass-assinatura, forjar-evidencia,
forjar-contraexemplo, afrouxar-invariante, promover-estado-proibido,
assumir-transicao-sem-fonte, dsp-offload, alsa-open, hw-params,
trigger, regulator-enable, gpio-toggle, suspend-cycle, flash, reboot,
UFS} (faltar, duplicar ou sobrar bloqueia), todas as 16 dimensões
presentes sem duplicar/desconhecer, estado, risco **e gate** idênticos
aos da matriz (plano não promove o estado proibido DL1 a desenho, não
rebaixa risco crítico de DL1 nem afrouxa gate),
critério/evidência/**lacuna** não-vazios e distintos entre si,
`acoes_permitidas=[]` e varredura de tokens de execução normalizada sem
acento/caixa e por palavra sem separadores (`a.play` não escapa, sem
falso positivo concatenando palavras vizinhas; comandos de
playback/captura/mixer/BT/modem, API ALSA de
abertura/hw-params/prepare/start, nó de som, ciclo de suspend,
`modprobe`, `devmem`, `i2cset`, `gpioset`, fastboot) em qualquer campo.
Teto: `MODELO_FORMAL_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`;
senão `BLOQUEADO_AUDIO6_SEM_DL0_DL1` + bloqueadores nomeados. Exit 0 só
no teto, 1 bloqueado, 2 erro de leitura.

Fixtures: 1 pass + 60 fails de 1 defeito (cada flag de autorização em
true — DL0, DL1, FS19xx, playback, captura, chamada, BT-SCO, USB, HDMI,
gravação, mixer, clock, firmware, blob, bypass-assinatura,
forjar-evidencia, forjar-contraexemplo, afrouxar-invariante,
promover-estado-proibido, assumir-transicao-sem-fonte, dsp, alsa-open,
hw-params, trigger, regulator, gpio, suspend-cycle, flash/reboot/UFS,
flashable, executar, authorizes —, executar 0, authorizes `"false"`,
DL1 em 1, ação agora, proibidos sem DL1/sem DL0/duplicado/extra, DL1 e
DL0 promovidos, risco de DL1 rebaixado, gate de DL1 afrouxado, dimensão
desconhecida/ausente/duplicada, sem critério/evidência/lacuna,
critério copiado como evidência, critério com comando, contrabando
acentuado, por separador, via BT e via API ALSA, campo extra no plano e
na dimensão, ações permitidas, lane/kernel errados).

## Gates futuros (fora desta lane)

1. Offline: estados/arestas/invariantes 7.3 derivados de fonte primária,
   com conjunto fechado de eventos de ambiente e fairness declarada.
2. Lacunas fechadas por fonte primária, uma a uma, sem executar e sem
   cair para DL1; contraexemplo só simbólico e reproduzível offline.
3. Só lane separada com OK explícito do Deivison discute execução;
   DL0/FS19xx/DL1/playback seguem proibidos até decisão dele em
   contrário — modelo formal completo não muda isso.
