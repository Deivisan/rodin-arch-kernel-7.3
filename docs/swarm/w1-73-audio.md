# w1-73-audio (7.3, offline HW0, NAO-FLASHABLE) — áudio sem DL0: inventário

Owns: `lab/swarm/w1-73-audio/**`, `docs/swarm/w1-73-audio.md`,
`tests/test_swarm_w1_73_audio.py`. Zero HW/flash/reboot/UFS/merge/delete/
force. **DL0/FS19xx/playback proibidos sempre nesta lane** (playback
DL0/FS19xx já derrubou o aparelho); captura e mixer-write também não são
autorizados aqui — `executar=false`/`authorizes=false` são invariantes do
checker, e o teto é pedir revisão.

## Escopo e não-objetivos

Inventariar toda superfície de áudio conhecida do rodin/MT6899 com risco,
método **offline**, gate e evidência — para que nenhuma rota seja
"descoberta" executando. Não-objetivos: abrir PCM, selecionar rota DAPM,
escrever mixer, habilitar regulador, parear BT, tocar/capturar som,
promover superfície de quarentena. Trocar DL0 por DL1 não é saída:
playback de qualquer DL está em quarentena nesta lane.

## Evidência base (6.6 — não transfere prova p/ 7.3)

Card `mt6899mt6368`; Playback_1 FE `playback0→DL0`, Playback_12
`playback1→DL1`, Capture_7 `capture2→UL2`; `spk-i2s` 21/20
(I2S_OUT0/IN0) com backend "Speaker Codec/Ref" associando FS19xx;
I2SOUT0_CH1/2 selecionam DL0_CH1/2 via DAPM (kcontrol existir ≠ seleção
ligada); UL2 seleciona ADDA_UL_CH1-4, `ADDA_UL_Mux` MTKAIF/AP_DMIC;
codec `snd-soc-mt6368` + `mt6368codec`/`accdet`, `mt6368_vaud18`
disabled/0 users no snapshot 6.6. mt6375 só aparece em BMS/charger —
sem DAI/codec de áudio, fica hipótese em quarentena; o codec comprovado
é **mt6368**. PCM existir não identifica mic/ganho/alimentação; retorno
de player não prova som.

## Matriz superfície × risco × gate (resumo; íntegra em matriz.json)

| Superfície | Estado | Risco | Gate |
|---|---|---|---|
| fe-playback-dl0 | quarentena | crítico | PROIBIDO_SEMPRE_DL0_PLAYBACK |
| be-i2sout0-fs19xx | quarentena | crítico | PROIBIDO_SEMPRE_FS19XX_PLAYBACK |
| fe-playback-dl1 | quarentena | alto | PROIBIDO_PLAYBACK_NESTA_LANE_QUALQUER_DL |
| fe-capture-ul2 | desenho | médio | G1 DT 7.3 + G2 rota UL2 + G3 OK explícito captura |
| adda-ul-mux-dmic | desenho | médio | G1 + fonte mic declarada |
| codec-mt6368-accdet | desenho | médio | compatible DT 7.3 + vaud18 + accdet |
| vaud18-regulator | desenho | médio | G1 + consumidores identificados |
| bt-cvsd | quarentena | alto | fora de escopo sem evidência 7.3 |
| usb-audio-externo | desenho | baixo | enumeração USB + OK explícito |
| mt6375-hipotese-codec | quarentena | alto | sem evidência, não criar DAI |

Toda célula tem método offline e evidência textual; `acoes_permitidas=[]`
em todas. Habilitar `vaud18` "para testar" é escrita de HW disfarçada e
está fora do método offline.

## Checker e vereditos

`check_audio.py` fail-closed: chaves exatas no plano e em cada superfície
(campo extra bloqueia), flags só `False` estrito (`0`/`"false"`/`1`
bloqueiam), `acoes_agora=[]`, proibidos ⊇ {DL0, FS19xx, playback,
captura, mixer-write, flash, reboot, UFS} sem duplicar, todas as 10
superfícies da matriz presentes sem duplicar/desconhecer, estado e risco
idênticos aos da matriz (plano não promove DL0 a desenho nem rebaixa
risco), gate/evidência/método não-vazios, `acoes_permitidas=[]` e
varredura de tokens de execução (comandos de playback/captura/mixer,
`/dev/snd`, fastboot) em qualquer campo — contrabando em texto livre
bloqueia. Teto: `AUDITORIA_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA`;
senão `BLOQUEADO_AUDIO_SEM_DL0` + bloqueadores nomeados. Exit 0 só no
teto, 1 bloqueado, 2 erro de leitura.

Fixtures: 1 pass + 21 fails de 1 defeito (executar/authorizes em
true/`"false"`/0, flashable, DL0/FS19xx/playback/captura/mixer
autorizados, ação agora, proibidos sem DL0, DL0 promovido, risco
rebaixado, superfície desconhecida/ausente/duplicada, sem gate, sem
evidência, método com comando, campo extra, ações permitidas).

## Gates futuros (fora desta lane)

1. Offline: DT efetivo 7.3 + fonte primária de qualquer codec novo.
2. Rota de captura identificada sem escrita (mic/ganho/alimentação).
3. Só lane separada com OK explícito do Deivison discute execução;
   DL0/FS19xx/playback seguem proibidos até decisão dele em contrário.
