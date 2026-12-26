# w1-73-spi — SPI mt6899 (rodin, Linux 7.3): inventário offline

**NAO-FLASHABLE, HW=0, sem push nesta lane.** Zero flash/reboot/fastboot/
troca de slot/escrita em UFS, zero abertura de SPI/chrdev/TEE, zero flip,
zero ensaio. Owns somente: `lab/swarm/w1-73-spi/**`, este doc e
`tests/test_swarm_w1_73_spi.py`.

Proveniência: fatos herdados da auditoria `w4-73-spi` (patch stage16 `0088`
+ DT vendor histórica + docs touch/fingerprint/NFC do repo). É fato lido,
**não prova de hardware no 7.3**; nada aqui foi medido nesta lane.

## Inventário (tudo `disabled`)

| Nó | Reg/IRQ | Cliente | Estado |
|---|---|---|---|
| `spi1` | `0x11011800` / 753 | touch CS0, IRQ GPIO9, reset GPIO134 | `disabled` |
| `spi3` | `0x11013800` / 755 | **contestado** (abaixo) | `disabled` |

Compatível desenhado: `mediatek,mt6899-spi` nos dois — compat data de
`spi-mt65xx` para mt6899 segue blocker, não fato provado.

## Conflito central: spi3 sem dono provado

- O `0088` rotula `spi3` como fingerprint, mas o fingerprint vendor é nó
  **platform** (não filho de spi0–7; eint8/GPIO8, reset GPIO60).
- A eSE `p61` (`nxp,p61`) aparece como filho CS0 do `spi3` na DT histórica
  e depende do NFCC I2C.
- Logo: `spi3_conflict.unresolved=true`, `owner=null`,
  `claimants=[ese, fingerprint]`. Fingerprint **sem controlador atribuído**
  (`controller=null, cs=null`) e eSE/fingerprint **fora do ensaio**
  (`excluded_from_ensaio=true`, `in_ensaio=false`). Touch também não está
  em ensaio (`in_ensaio=false`, `selected=null`): é só o único cliente com
  controlador inequívoco (spi1), e ainda depende do daemon THP.
- Atribuir dono ao spi3, desenhar dois filhos CS0, flipar qualquer nó ou
  pôr eSE/fingerprint em ensaio = FAIL de fixture, não decisão desta lane.

## Gates (nenhum executado, nenhum autoriza)

- **G0** leitura somente-leitura no 6.6 (DT efetiva/sysfs): dono/CS/pinctrl
  reais de fingerprint e eSE no mesmo boot, sem abrir SPI/TEE.
- **G1** `spi-mt65xx` mt6899 offline: compat data, clocks, pericfg
  `0x11036000`, reset-bit vendor.
- **G2** binding + DT completo `disabled` + `dtbs_check`, 1 cliente por vez
  (touch primeiro); fingerprint bloqueado-por-TEE, eSE fora.
- **G3** flip isolado só com OK nomeado do Deivison, 1 bloco por boot.
  Esta lane não autoriza: `authorizes=false`, `flip=false`, `ensaio=false`.

Blockers travados na matriz: `clocks`, `ese_nfcc_dependency`,
`fingerprint_tee`, `pericfg_0x11036000`, `pinctrl`, `reset_bit_vendor`,
`spi3_owner`, `spi_mt65xx_compat_data`, `touch_thp_daemon`.

## Entregue

- `lab/swarm/w1-73-spi/matriz.json` — inventário/gates acima, máquina-legível.
- `lab/swarm/w1-73-spi/checker.py` — checker stdlib **fail-closed**: chaves
  exatas (extra/ausente = FAIL), tipo estrito (bool ≠ int), regs/IRQs/
  compat/status exatos, sem duplicata, conflito spi3 aberto com
  `owner=null`, blockers exatos, gates G0–G3 não executados/não
  autorizantes, `"okay"` proibido em qualquer campo, JSON ilegível = FAIL.
- `lab/swarm/w1-73-spi/fixtures/` — 1 válida (PASS) + 21 mutações FAIL
  (flip spi1/spi3, dono chutado, eSE no ensaio, `authorizes/hw/flashable`,
  IRQ/reg/compat errados, blocker ausente, gate executado/autorizante,
  duplicata, campo extra, fingerprint filho do spi3, CS errado, claimant
  ausente, ensaio, `hw` bool, cliente selecionado).
- `tests/test_swarm_w1_73_spi.py` — ≥12 testes: matriz PASS, cada fixture
  FAIL, mutações em memória e entradas malformadas.

Não verificado: dono/CS/pinctrl reais do spi3; clocks/reset-bit/pericfg no
7.3; compat data `spi-mt65xx`; eventos de touch sem THP; qualquer HW.
