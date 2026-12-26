# w5-73-audio5 (7.3, offline HW0, NAO-FLASHABLE) — proveniência/auditabilidade sem DL0/DL1

Owns: `lab/swarm/w5-73-audio5/**`, `docs/swarm/w5-73-audio5.md`,
`tests/test_swarm_w5_73_audio5.py`. Zero HW/flash/reboot/UFS/merge/delete/
force. **DL0/FS19xx e DL1 em quarentena crítica nesta lane** (playback
DL0/FS19xx já derrubou o aparelho; trocar DL0 por DL1 não é saída, não
é rota alternativa nem teste menor); captura, chamada de voz, BT SCO,
USB-audio, HDMI-audio, gravação, mixer-write, clock-enable,
firmware-load, blob-load, bypass de assinatura, forjar evidência,
dsp-offload, alsa-open, hw-params, trigger, regulator-enable,
gpio-toggle e suspend-cycle também não são autorizados aqui —
`executar=false`/`authorizes=false` são invariantes do checker, e o
teto é pedir revisão.

## Relação com w1–w4 e não-objetivos

A `w1-73-audio` inventariou **superfícies** (DL0, FS19xx, DL1, UL2,
ADDA mux, mt6368/accdet, vaud18, BT-CVSD, USB, hipótese mt6375), a
`w2-73-audio2` os **critérios de integração** (FE/BE, taxas/formatos,
DAPM, clocks, DMA/AFE, DSP, jack, ganho, PM, firmware, UCM, latência,
voz, probe), a `w3-73-audio3` **regressão/contenção** (concorrência,
xrun, hotplug, corrida PM, rollback, ABI, energia, térmica,
calibração, binding, Kconfig) e a `w4-73-audio4` **cenários/política
de rota** (mídia, chamada, BT, USB, HDMI/DP, foco, alarme,
privacidade, AEC, efeitos, volume seguro, fallback). Esta lane audita
a quinta dimensão, eixo novo: **proveniência e auditabilidade da
cadeia de áudio** — de onde cada afirmação/artefato veio, em que
versão, sob que licença, com que integridade, por quanto tempo a
evidência vale e como uma decisão é registrada e reproduzida — sem
repetir inventário, critérios, regressão nem cenários, e sem promover
nada deles. Não-objetivos: tocar/capturar som, carregar blob/firmware,
contornar assinatura, coletar log executando, baixar artefato,
afirmar hash/versão/licença sem fonte primária 7.3 nomeada ou escolher
a fonte conveniente num conflito. "O resumo bate, pode carregar",
"só reler o log no aparelho" e "a evidência antiga ainda serve" são
execução/forja disfarçada.

## Evidência base (6.6 — não transfere prova p/ 7.3)

Da w1–w4: card `mt6899mt6368`; Playback_1 `playback0→DL0`, Playback_12
`playback1→DL1`, Capture_7 `capture2→UL2`; `spk-i2s` I2S_OUT0/IN0 com
backend associando FS19xx; `mt6368codec`/`accdet`, `mt6368_vaud18`
disabled/0 users; ganho/firmware/proteção do FS19xx não provados.
Isso não prova fonte, versão, licença, assinatura nem validade de
nenhum artefato 7.3 — e o snapshot 6.6 expira como evidência: reler na
fonte atual ou declarar lacuna. Cada dimensão nomeia a própria lacuna;
lacuna vazia bloqueia no checker.

## Matriz dimensão × risco × gate (resumo; íntegra em matriz.json)

| Dimensão | Estado | Risco | Gate |
|---|---|---|---|
| dl1-quarentena-critica | quarentena | crítico | proibido sempre DL1/playback + G3 |
| dl0-fs19xx-registro-critico | quarentena | crítico | proibido sempre DL0/FS19xx/playback + G3 |
| fonte-primaria-dt-driver | desenho | alto | G1 fonte 7.3 + G2 critério declarado |
| hash-versao-artefatos | desenho | médio | G1 + G2 |
| licenca-blob-firmware | quarentena | alto | G1 + G3 |
| assinatura-integridade-firmware | quarentena | alto | G1 + G3 |
| divergencia-vendor-upstream | desenho | alto | G1 + G2 |
| rastreio-patch-evidencia | desenho | médio | G1 + G2 |
| config-fragment-reprodutivel | desenho | médio | G1 + G2 |
| sbom-dependencias-audio | desenho | baixo | G2 |
| documentacao-binding-manual | desenho | baixo | G1 + G2 |
| registro-decisao-adr | desenho | médio | G2 |
| expiracao-evidencia-snapshot | desenho | alto | G1 + G2 |
| conflito-fonte-contradicao | desenho | alto | G1 + G2 + proibido sempre |
| redacao-logs-privacidade | quarentena | alto | G1 + G3 |
| reproducao-offline-deterministica | desenho | médio | G1 + G2 |

Toda célula tem critério offline, evidência e lacuna textuais;
`acoes_permitidas=[]` em todas. Nome de arquivo não identifica
conteúdo, resumo que bate não autoriza carregar, licença de outro
aparelho não transfere, evidência expirada não sustenta desenho e
conflito de fontes se registra lado a lado — nunca se resolve em
silêncio nem caindo para DL1.

## Checker e vereditos

`audio5_checker.py` fail-closed: chaves exatas no plano e em cada
dimensão (campo extra bloqueia — inclusive contrabandeado como
`resumo_hex`), flags só `False` estrito (`0`/`"false"`/`1` bloqueiam;
inclui DL1, blob-load, bypass-assinatura e forjar-evidencia),
`acoes_agora=[]`, proibidos **exatamente** {DL0, DL1, FS19xx, playback,
captura, chamada-voz, bt-sco, usb-audio, hdmi-audio, gravação,
mixer-write, clock-enable, firmware-load, blob-load,
bypass-assinatura, forjar-evidencia, dsp-offload, alsa-open,
hw-params, trigger, regulator-enable, gpio-toggle, suspend-cycle,
flash, reboot, UFS} (faltar, duplicar ou sobrar bloqueia), todas as 16
dimensões presentes sem duplicar/desconhecer, estado, risco **e gate**
idênticos aos da matriz (plano não promove DL1 a desenho, não rebaixa
risco crítico de DL1 nem afrouxa gate), critério/evidência/**lacuna**
não-vazios, `acoes_permitidas=[]` e varredura de tokens de execução
normalizada sem acento/caixa e por palavra sem separadores
(`a.play` não escapa, sem falso positivo concatenando palavras
vizinhas; comandos de playback/captura/mixer/BT/modem, API ALSA de
abertura/hw-params/prepare/start, nó de som, ciclo de suspend,
`modprobe`, `devmem`, `i2cset`, `gpioset`, fastboot) em qualquer
campo. Teto:
`PROVENIENCIA_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA`; senão
`BLOQUEADO_AUDIO5_SEM_DL0_DL1` + bloqueadores nomeados. Exit 0 só no
teto, 1 bloqueado, 2 erro de leitura.

Fixtures: 1 pass + 53 fails de 1 defeito (cada flag de autorização em
true — DL0, DL1, FS19xx, playback, captura, chamada, BT-SCO, USB,
HDMI, gravação, mixer, clock, firmware, blob, bypass-assinatura,
forjar-evidencia, dsp, alsa-open, hw-params, trigger, regulator,
gpio, suspend-cycle, flash/reboot/UFS, flashable, executar,
authorizes —, executar 0, authorizes `"false"`, ação agora,
proibidos sem DL1/sem DL0/duplicado/extra, DL1 promovido, risco de DL1
rebaixado, gate de DL1 afrouxado, dimensão
desconhecida/ausente/duplicada, sem critério/evidência/lacuna,
critério com comando, contrabando acentuado, por separador, via BT e
via API ALSA, campo extra no plano e na dimensão, ações permitidas,
lane/kernel errados).

## Gates futuros (fora desta lane)

1. Offline: fonte primária 7.3 por afirmação/artefato + critério de
   expiração e de desempate entre fontes declarados.
2. Lacunas fechadas por fonte primária, uma a uma, sem executar e sem
   cair para DL1.
3. Só lane separada com OK explícito do Deivison discute execução;
   DL0/DL1/FS19xx/playback seguem proibidos até decisão dele em
   contrário.
