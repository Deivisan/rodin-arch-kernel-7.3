# w11-73-mtd11 — MTD × UFS block (rodin/MT6899, Linux 7.3)

**NAO-FLASHABLE, HW=0, authorizes=false.** Checker offline
fail-closed do modelo declarado: primário `ufs_block`
(`ufshcd-mediatek`/`scsi_block`), presença MTD/UBI/mtdblock e
`CONFIG_MTD*` em **null exato**, contadores de
erase/write/discard/format em zero exato, operações só de
classificação/metadado `ro` sobre `ufs_block`, partições só
`ufs_block_partition` sem geometria MTD. Zero erase/write sempre;
nada abre dispositivo, lê LUN, faz query ou executa o manifesto.

- `mtd11_matrix.py` — matriz do modelo (dados).
- `mtd11_checker.py` — checker + CLI (0 PASS, 1 FAIL, 2 ilegível).
- `fixtures/` — 47 fixtures sintéticas (4 pass, 43 fail).
- Doc: `docs/swarm/w11-73-mtd11.md`; testes:
  `tests/test_swarm_w11_73_mtd11.py` (`unittest.TestCase`).

Uso: `python3 mtd11_checker.py fixtures/pass-base-ufs-block-mtd-null.json`
