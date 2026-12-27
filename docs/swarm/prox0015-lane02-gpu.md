# prox-0015-lane02-gpu — objeto Panthor fail-closed (7.3 NAO-FLASHABLE)

Celula: driver GPU Panthor, objeto. Placar citado na origem: **153/190
REFUTADO/STALE — nunca placar vigente** (re-auditoria 0650 @555161c:
66/119/5 nao oficial, sem % nova fechada), **HW=0/190 NAO-FLASHABLE**,
`gpu_status=disabled`, zero flash/reboot/UFS/DL0. PanVK 6.6 nao transfere.
Esta lane nao duplica gpu5 (claims/ledger) nem gpu6 (power/clock/devfreq):
ela trava especificamente o **objeto** — Kconfig, Makefile, lista de `.o`,
binding, firmware CSF e probe — no estado honesto TODO/NAO-RODADO.

## O que esta provado (offline, nesta lane)

- `panthor_objeto.json`: manifesto com os 7 objetos parciais esperados
  (`panthor_drv.o` … `panthor_devfreq.o`, lista a confirmar contra o
  Makefile do tree 7.3) + composto `panthor.o`, todos `NAO-RODADO` com
  `sha256`/`tamanho_bytes`/`toolchain` = `null`. Nenhum `.o` foi compilado,
  medido ou hasheado aqui — dizer o contrario reprova no checker.
- `CONFIG_DRM_PANTHOR`: simbolo nomeado, estado
  `TODO_NAO_VERIFICADO_NO_TREE` (nao conferido no tree, nao reivindicado
  como `y`/`m`).
- Binding: `compatible_mt6899=null`. Genericos/chutados
  (`arm,mali-valhall-csf`, `mediatek,mt6899-mali`, …) estao listados como
  proibidos sem schema + fonte primaria.
- Firmware CSF: `nome=null`, `carregado=false`. Probe/render:
  `NAO-RODADO`, nao reivindicaveis.
- Checker fail-closed (`check_panthor_objeto.py`, stdlib): schema estrito
  (chave extra reprova), tipo estrito (bool nao e int), placar travado em
  153/190 REFUTADO/STALE (constante herdada no checker, a corrigir na
  lane 02 do placar; nao e placar vigente) HW0, gates todos NAO-RODADO,
  QEMU declarado como nao-prova
  (virt sem Mali). Fixtures pass/fail + testes com 22 mutacoes.

## O que NAO esta provado

Compile `.o`, dt_binding_check, dtbs_check, probe HW e QEMU:
**NAO-RODADO**. Fechamento exige, nesta ordem: Makefile/Kconfig conferidos
na fonte do tree 7.3; compile real com log/toolchain/tamanho/sha256 por
objeto; binding mt6899 com schema e fonte primaria; firmware CSF com
fonte; probe HW so com OK explicito do Deivison; re-auditoria independente
(autor nao credita a propria celula). Ate la a celula segue aberta e o
placar nao sobe por esta lane.

Rollback: nao mergear. Owns: `lab/swarm/prox0015-lane02-gpu/**`,
`docs/swarm/prox0015-lane02-gpu.md`, `tests/test_swarm_prox0015_lane02_gpu.py`.
