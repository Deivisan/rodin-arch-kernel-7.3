# w3-73-pac3 — transacao pacman declarada do kernel 7.3 (offline)

**NAO-FLASHABLE, HW=0%.** Checker fail-closed de um plano de transacao
pacman declarado em JSON (politica, alvos/versoes, assinaturas, hooks
ALPM, protecao do kernel em execucao, rollback por cache, `.pacnew`/
`.pacsave`, espaco) para um futuro `linux-rodin` 7.3/aarch64. Nao
executa pacman/makepkg/mkinitcpio, nao le `/etc/pacman.conf`, banco
local, cache nem keyring reais, nao instala/remove/atualiza nada.

- `w3_73_pac3_checker.py <transacao.json|fixture.json>` — rc0
  `PASS_OFFLINE_NAO_FLASHABLE`, rc1 `FAIL_CLOSED`, rc2
  `RECUSADO_NUNCA_EXECUTAR` (executar/authorizes_flash/operacao !=
  auditar ou token de comando/bypass em qualquer string).
- `w3_73_pac3_gerador.py [--check]` — regenera `fixtures/` (delta0).
- `fixtures/01..60` — 1 valida + 59 negativas de 1 defeito
  (7 recusas rc2, 52 fail-closed rc1).

Distinto da w1-73-pac (receita PKGBUILD/.SRCINFO): aqui o objeto e a
**transacao** que um dia instalaria o pacote, auditada antes de existir.

Gate real segue fechado: external_anchor, real_pkgbuild_review,
hw_boot_one_block_rollback, deivison_explicit_ok.
