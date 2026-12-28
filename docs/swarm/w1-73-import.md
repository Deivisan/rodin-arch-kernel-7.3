# w1-73-import (7.3, offline HW0, NAO-FLASHABLE) — inventário dos staging

Owns: `lab/swarm/w1-73-import/**`, `docs/swarm/w1-73-import.md`,
`tests/test_swarm_w1_73_import.py`. Zero HW/flash/reboot/UFS/push/merge/
delete/force. Esta lane **não importa nada**: inventaria e trava o plano;
`executar=false`/`authorizes=false` são invariantes do checker e o teto é
pedir revisão.

## Snapshot (medido, não o número do dispatch)

Dispatch falava em **277** arquivos staging. Medição em
2026-12-26T00:43:12-03:00 (America/Bahia) de todos os
diretórios de staging locais das lanes w1 (fora do repo), excluindo esta lane e
`__pycache__`/`*.pyc`: **1.103 arquivos em 49 lanes — 38 prontas**
(lab+docs+tests presentes), **9 incompletas, 2 vazias, 0 colisões de
destino** (nenhum path relativo repetido entre lanes, ou seja, importar
todas não sobrescreveria arquivo de outra lane). A diferença p/ 277 é
crescimento das lanes paralelas entre dispatch e medição — por isso o
checker prende o plano ao snapshot: plano declarando total 277 **bloqueia**
(fixture `fail-total-arquivos-277`), e qualquer divergência futura com o
disco exige re-inventário, nunca importação por cima no escuro.

`inventario.json` guarda, por lane: estado
(`pronta`/`incompleta`/`vazia`), contagem, categorias lab/docs/tests/outro
e, por arquivo, path relativo ao `tree/`, bytes e sha256 — o suficiente p/
conferir integridade e destino antes de qualquer cópia futura.

## Checker e vereditos

`check_import.py` fail-closed: chaves exatas no plano e em cada lane
(campo extra bloqueia), flags só `False` estrito (`0`/`"false"`/`1`
bloqueiam) incl. `push_autorizado`/`merge_autorizado`/
`importar_agora_autorizado`, `acoes_agora=[]`, proibidos ⊇ {push, merge,
flash, reboot, UFS, delete-branch, force-push, importar-sem-revisao} sem
duplicar, `total_arquivos`/`total_lanes` idênticos ao snapshot, todas as
lanes do snapshot presentes sem duplicar/desconhecer, estado e contagem
por lane idênticos ao snapshot (incompleta não se promove a pronta),
gate/evidência/método não-vazios, `acoes_permitidas=[]`, integridade do
próprio inventário (soma = total, sha256 de 64 hex, path sem escape
`../`/absoluto, zero colisão de destino) e varredura de tokens de
execução (`git push`, `git merge`, `gh pr merge`, fastboot, `rm -rf`,
`--force`) em qualquer campo. Teto:
`INVENTARIO_OFFLINE_COMPLETO_PEDIR_REVISAO_IMPORT_PROIBIDO`; senão
`BLOQUEADO_IMPORT_SEM_REVISAO` + bloqueadores nomeados. Exit 0 só no teto,
1 bloqueado, 2 erro de leitura.

Fixtures: 1 pass + 22 fails de 1 defeito (executar/authorizes em
true/`"false"`/0, flashable, push/merge/importar-agora autorizados, ação
agora, ações permitidas, campo extra, total 277 velho, total de lanes
errado, proibidos sem push, lane ausente/duplicada/desconhecida, estado
promovido, contagem divergente, sem gate/evidência, método com comando,
kernel errado).

## Gates futuros (fora desta lane)

1. Re-inventariar no momento da importação e conferir sha256 arquivo a
   arquivo; lane incompleta/vazia só entra quando completar lab+docs+tests
   ou for explicitamente descartada na revisão.
2. Revisão humana do diff consolidado (owns por lane, sem colisão).
3. Só lane separada com OK explícito do Deivison copia/pusha; esta lane
   nunca autoriza.
