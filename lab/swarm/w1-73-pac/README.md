# w1-73-pac — manifesto pacman/Arch do kernel 7.3 (offline)

**NAO-FLASHABLE, HW=0%.** Checker fail-closed de um manifesto JSON
declarado estilo PKGBUILD/.SRCINFO para um futuro `linux-rodin`
7.3/aarch64. Nao executa pacman/makepkg/mkinitcpio, nao le
`/etc/pacman.conf` nem banco local, nao instala/remove, nao toca
boot/UFS/hardware. Convencoes de caminho sao declaradas (doc da lane),
nao captura de HW nem PKGBUILD real.

- `w1_73_pac_checker.py <manifesto.json|fixture.json>` — rc0
  `PASS_OFFLINE_NAO_FLASHABLE`, rc1 `FAIL_CLOSED`, rc2
  `RECUSADO_NUNCA_EXECUTAR` (executar/authorizes_flash/operacao !=
  auditar ou token de comando perigoso em qualquer string).
- `w1_73_pac_gerador.py [--check]` — regenera `fixtures/` (delta0).
- `fixtures/01..44` — 1 valida + 43 negativas de 1 defeito
  (6 recusas rc2, 37 fail-closed rc1).

Gate real segue fechado: external_anchor, real_pkgbuild_review,
hw_boot_one_block_rollback, deivison_explicit_ok.
