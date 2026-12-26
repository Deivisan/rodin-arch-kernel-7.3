# w10-73-soundwire10 (7.3, offline HW0, NAO-FLASHABLE) — SoundWire desenho, presença null

Owns: `lab/swarm/w10-73-soundwire10/**`, `docs/swarm/w10-73-soundwire10.md`,
`tests/test_swarm_w10_73_soundwire10.py`. Zero HW/flash/reboot/UFS/merge/
delete/force/push nesta lane (staging). **DL0/FS19xx e DL1 em quarentena
crítica** (playback DL0/FS19xx já derrubou o aparelho; DL1 não é rota de
fuga nem teste menor); habilitar SoundWire, enumerar barramento, iniciar
stream, aplicar bank-switch, playback, captura, mixer-write,
clock/regulator/gpio, firmware/blob-load, bypass de assinatura, forjar
evidência, dsp-offload, alsa-open, hw-params, trigger e suspend-cycle
também não são autorizados — `executar=false`/`authorizes=false`/
`prova_hw=0` são invariantes do checker, e o teto é pedir revisão.

## Eixo novo e relação com w1–w9

A `w1-73-audio` inventariou superfícies, a `w2-73-audio2` critérios de
integração, a `w3-73-audio3` regressão/contenção, a `w4-73-audio4`
cenários/política de rota, a `w5-73-audio5` proveniência, a
`w6-73-audio6` modelo formal e a `w9-73-alsaucm9` o desenho UCM com
rotas null. Nenhuma delas menciona SoundWire (varredura `grep -ril
soundwire docs/swarm lab/swarm tests` vazia antes desta lane). Esta lane
audita a dimensão que nenhuma desenhou: **o desenho SoundWire (MIPI) em
si** — master/controller, slave/codec, data-port, stream, clock/frame,
enumeração/device-id, bank-switch e DT binding — com a prova offline de
que **a presença é null**: master, slave, barramento e dt_node do 7.3
são `null`, e presença/endereço/stream de toda dimensão são `null`.
Presença null honesta vale mais que master/slave inventados a partir de
outro SoC: um desenho "completo" copiado apontaria o stream para
DL0/DL1, exatamente as rotas proibidas. Não-objetivos: afirmar que o
MT6899 tem bloco SoundWire, nomear compatible/endereço/frequência sem
fonte primária, tratar I2S como SoundWire ou deixar o desenho virar
autorização ("o SoundWire está desenhado, é só enumerar" é execução
disfarçada).

## Evidência base (6.6 — não transfere prova p/ 7.3)

Das lanes anteriores: card `mt6899mt6368` no snapshot 6.6; Playback_1
`playback0→DL0`, Playback_12 `playback1→DL1`, Capture_7
`capture2→UL2`; `spk-i2s` I2S_OUT0/IN0 com backend associando FS19xx;
`mt6368codec`/`accdet`, `mt6368_vaud18` disabled/0 users; ganho/
firmware/proteção do FS19xx não provados. Consequência para o
SoundWire: a única interface de speaker conhecida é **I2S, não
SoundWire**, e ela termina em DL0 — logo não há slave, data-port nem
stream honesto para declarar, e renomear a interface não muda o risco.
Master/slave/barramento/dt_node do 7.3 são `null` no contrato; o
snapshot 6.6 fica registrado só como ausência de menção, nunca como
identidade 7.3.

## Matriz dimensão × estado × gate (íntegra em soundwire10_contrato.json)

| Dimensão | Estado | Risco | Presença/endereço/stream |
|---|---|---|---|
| master-controller | desenho | alto | null / null / null |
| slave-codec-hipotese | quarentena | alto | null / null / null |
| data-port | desenho | médio | null / null / null |
| stream-transporte | quarentena | crítico | null / null / null |
| clock-frame | desenho | alto | null / null / null |
| enumeracao-device-id | desenho | médio | null / null / null |
| bank-switch | desenho | alto | null / null / null |
| dt-binding | desenho | alto | null / null / null |
| firmware-blob | quarentena | alto | null / null / null |
| spk-i2s-nao-soundwire | desenho | alto | null / null / null |
| dl0-fs19xx | quarentena | crítico | null / null / null |
| dl1 | quarentena | crítico | null / null / null |

Toda célula tem critério, evidência e lacuna textuais distintos entre
si e `acoes_permitidas=[]`. Gate de saída de qualquer item desenhado:
G1 fonte primária 7.3 (DT/header vendor) provando o bloco + G2 desenho
revisado + G3 OK explícito do Deivison em lane separada. Item em
quarentena não sai por desenho: DL0/DL1/stream só saem por decisão dele
com causa raiz provada.

## Checker, modelo e vereditos

`soundwire10_check.py` fail-closed: chaves exatas no topo, presença e
cada dimensão (campo extra bloqueia, inclusive contrabandeado como
`timeout_ms`), flags só `False` estrito (`0`/`"false"`/`1` bloqueiam),
`prova_hw=0` inteiro (bool bloqueia), `acoes_agora=[]`, proibidos
**exatamente** {DL0, DL1, FS19xx, playback, captura, soundwire-enable,
soundwire-enumerar, stream-start, bank-switch-aplicar, clock-enable,
regulator-enable, gpio-toggle, mixer-write, firmware-load, blob-load,
bypass-assinatura, forjar-evidência, dsp-offload, alsa-open, hw-params,
trigger, suspend-cycle, flash, reboot, UFS} (faltar/sobrar bloqueia),
master/slave/barramento/dt_node 7.3 `null` obrigatórios, ids exatos sem
duplicar/desconhecer, estado **e risco** idênticos ao esperado (plano
não promove DL0/slave nem rebaixa DL1), presença/endereço/stream `null`
e `acoes_permitidas=[]` em tudo, critério/evidência/lacuna não-vazios e
distintos e varredura de tokens de execução normalizada sem acento/caixa
e por palavra (`a.play`, `ámíxer` e `sdw_enable` não escapam; comandos
de playback/captura/mixer, API do barramento, nó de som, `modprobe`,
`devmem`, fastboot) em qualquer string. `soundwire10_modelo.py` é puro:
resolver presença, slave ou stream devolve sempre `None` — inclusive
com contrato adulterado afirmando presença ou apontando para DL1/`dl-0`
— e ações permitidas são sempre `[]`. Teto:
`DESENHO_SOUNDWIRE_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`;
senão `BLOQUEADO_SOUNDWIRE10_PRESENCA_NULL_SEM_DL0_DL1` + bloqueadores
nomeados. Exit 0 só no teto, 1 bloqueado, 2 erro de leitura.

Fixtures: 35 negativas de 1 defeito (authorizes/executar/flashable,
authorizes string, executar 0, prova_hw 1/bool, kernel 6.6, rótulo
FLASHABLE, ação agora, proibidos sem DL0/sem DL1/extra, master/slave/
dt_node inventados, presença/endereço preenchidos, stream→DL0,
stream→DL1-fuga com separador, DL0 promovido, DL1 risco rebaixado,
slave promovido, ações permitidas, dimensão ausente/duplicada/
desconhecida, campo extra no topo e na dimensão, lacuna vazia,
critério=evidência, contrabando de comando/separador/acentuado/`sdw_`)
— todas exit 1. Testes: 16 em `tests/test_swarm_w10_73_soundwire10.py`
(unittest, sem pytest).

## Gates futuros (fora desta lane)

1. Offline: fonte primária 7.3 (DTS efetivo/header vendor) provando ou
   refutando bloco SoundWire no MT6899; sem isso a presença segue null.
2. Se um dia houver slave provado: device-id, data-port e clock só de
   fonte primária, e stream continua proibido enquanto DL0/DL1 estiverem
   em quarentena.
3. Só lane separada com OK explícito do Deivison discute enumerar
   barramento ou executar áudio; DL0/FS19xx/DL1/playback seguem
   proibidos até decisão dele em contrário.
