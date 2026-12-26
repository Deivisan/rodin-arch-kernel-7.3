# w14-73-overlayfs14 — desenho overlayfs rootfs RO + tmpfs: checker fail-closed (7.3, BLOCKED, HW0)

Lane offline de forma. **NAO-FLASHABLE, HW=0, `authorizes=false`,
verdict BLOCKED, sem push.** Zero flash/reboot/UFS-write/merge/
delete/force-push/escrita no rodin. **Nenhum mount é alegado ou
executado nesta lane** — nem overlayfs, nem tmpfs, nem lower RO.
Gates apply/checkpatch/dtc/dtbs_check/QEMU/HW: `NAO-RODADO`
(declarar PASS de gate aqui é FAIL do checker).

## Eixo

Desenho (não execução) de rootfs somente-leitura como `lowerdir`
do overlayfs, com `upperdir`/`workdir` em tmpfs e `merged` como
raiz gravável efêmera. É o eixo onde caminho plausível
(`/lower`, `/`), tamanho de tmpfs "razoável", formato "óbvio"
(squashfs/erofs) e opções "padrão" (`metacopy=on,index=on`,
`volatile`) entram disfarçados de planejamento e viram premissa
sem rootfs confirmado, sem decisão registrada, sem medição de
RAM e sem HW. Regras do overlayfs que o desenho terá de respeitar
quando houver evidência — workdir no mesmo filesystem do upper,
lower RO sem escrita, whiteout/opaque no upper, copy-up ao
escrever — são perguntas registradas nos slots, não fatos do rodin.

Esta lane é o gate dessa etapa: o desenho existe como registro de
slots, mas **todo valor é obrigatoriamente null** (null honesto).
Por slot, só `motivo`, `evidencia_faltante` e `desbloqueio` —
enums fechados e compatíveis por slot, sem texto livre. Valor
preenchido, placeholder (`""`, `"tbd"`, `0`, `false`, `[]`) e
proveniência não-nula sem dado são FAIL. Preencher slot é lane
futura, com rootfs/decisão/medição/HW e proveniência — não esta.

## Slots do desenho (14, ordem canônica)

`lower_rootfs_origem`, `lower_rootfs_formato`, `lower_montagem_ro`,
`upper_tmpfs_tamanho`, `upper_tmpfs_opcoes`, `workdir_local`,
`merged_ponto_montagem`, `opcoes_overlayfs`, `modo_volatile`,
`persistencia_upper`, `whiteout_opaque`, `copy_up_politica`,
`initramfs_integracao`, `criterio_aceite_hw` — registro em
`overlayfs14_slots.py` (ex.: `criterio_aceite_hw` só aceita
`sem_hw73`/`medicao_hw73`/`executar_hw73_autorizado`; motivo de
outro slot é FAIL). Slot faltando, extra, duplicado ou fora de
ordem é FAIL: slot omitido em silêncio finge não ter a pergunta
(ex.: omitir `persistencia_upper` esconderia que tmpfs perde o
upper no reboot).

## Contabilidade (ledger)

`resumo` recalculado dos slots (`overlayfs14_ledger.py`): 14
total, 14 null, 0 preenchidos, 14 com motivo. Resumo que mente,
bool/float/str em contagem e chave extra são FAIL.

## Travas do topo (fail-closed, sem exceção)

Mesmo o desenho null completo continua BLOCKED: `verdict=BLOCKED`,
`authorizes=false` (`0` e `"false"` não passam), `flashable=false`,
`hw_executado=0` (int), 6 gates `NAO-RODADO`, `estado=NULO_HONESTO`
(estado `MONTADO` é FAIL: mount não foi alegado nem executado).
Chave extra/faltando em qualquer nível, float em qualquer lugar,
chave JSON duplicada e constante `NaN`/`Infinity` são FAIL.
Schema/lane/kernel divergentes são FAIL.

## Fixtures e testes

38 fixtures JSON de 1 linha em
`lab/swarm/w14-73-overlayfs14/fixtures/` (≥12 exigidas), com
`manifest.json` (pass + trecho do motivo de cada fail): 4 pass
(matriz canônica e 3 rotações válidas de motivo/evidência/
desbloqueio, sempre null) e 34 fail, um motivo cada — travas do
topo, estado montado, gate PASS inventado/faltando, valor
inventado por eixo (lower, formato, tamanho de tmpfs, merged,
opções, volatile), placeholders, slot faltando/extra/fora de
ordem, motivo genérico/incompatível, evidência/desbloqueio
incompatíveis, resumo mentiroso/bool, proveniência inventada,
chave extra, float, kernel/schema divergentes.

Testes em `tests/test_swarm_w14_73_overlayfs14.py` (≥12 casos):
matriz canônica, pass/fail com trecho do motivo, órfãs, registro
de slots, ledger, mutações (preencher qualquer slot, travas, gate
PASS), JSON estrito, CLI (exit 0/1/2), módulos prefixados
`overlayfs14_` e scan da lane sem vazamento. Rodar da raiz da
árvore: `python3 -m unittest tests.test_swarm_w14_73_overlayfs14 -v`
ou `lab/swarm/w14-73-overlayfs14/run.sh` para matriz + pass.
