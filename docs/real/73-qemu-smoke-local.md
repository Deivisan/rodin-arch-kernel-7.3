# QEMU smoke 7.3 — Image+DTB local (2026-12-26)

NAO-FLASHABLE, HW=0. Smoke em emulador na maquina de build local (QEMU 11.2.0,
machine `virt`, cortex-a57, 1 GiB, timeout 45 s). Sem push.

Artefatos provados (build série 0001–0112, HEAD `67a7944aefe7`):

- `Image` 23.906.312 B, sha256 `21c972ab…a5e0`,
  `Linux 7.3.11-rodin73-00112-g67a7944aefe7`.
- `mt6899-rodin.dtb` 29.501 B, sha256 `c78308be…e204`.

## Resultado

1. **Image na machine virt (`--virt`, DTB gerado pelo QEMU): PASS.**
   `QEMU_SMOKE_OK` em ~1 s: boot completo até
   `VFS: Unable to mount root fs on unknown-block(0,0)` — panic esperado
   sem rootfs/initramfs. Prova que a Image arranca, inicializa
   IRQ/timer/drivers built-in e chega ao VFS.
2. **Image + DTB rodin na machine virt: FAIL esperado e diagnosticado.**
   Com `earlycon=pl011,0x09000000 keep_bootcon` o log mostra
   `Linux version`, machine model rodin e reserved-memory, depois
   `synchronous external abort` em `gic_of_init+0x78` e panic
   "Attempted to kill the idle task". Causa: o DTB rodin descreve
   console `mtk8250@0x11001000` e GIC MT6899, que não existem na
   machine `virt` (PL011 em `0x09000000`, GIC em `0x08000000`).
   Não é regressão da Image; é incompatibilidade DTB×machine.
   Sem o earlycon explícito o log saía vazio (stdout-path do DTB
   aponta pro UART MTK) e o smoke falhava sem diagnóstico.

## Correções no script

- `-append` com `earlycon=pl011,0x09000000 console=ttyAMA0
  keep_bootcon` (antes: `earlycon` pelado, log vazio com DTB rodin).
- Modo `--virt <Image> [initramfs]`: omite `-dtb`, QEMU gera o DTB
  da virt — é o modo que prova a Image em CI/local.
- Veredito reconhece abort em `gic_of_init` e falha com a causa,
  em vez de "panic precoce" genérico. Continua fail-closed:
  PASS só com marcador de init/VFS.
- Self-test 11/11 negativos; unittest 9/9 (stub), incluindo modo
  `--virt` sem `-dtb` e diagnóstico de GIC.

## Limites

- Não prova o DTB rodin, nenhum driver MT6899, nem boot em hardware.
- DTB via `dumpdtb` reaplicado com `-dtb` pendurou sem saída nesta
  tentativa; o caminho provado é o DTB que o QEMU gera sozinho.
- Próximo passo real: initramfs mínimo no modo `--virt` pra chegar
  em `Run /init`, e/ou machine/QEMU com mapa MT6899 antes de
  qualquer smoke do DTB rodin. Flip/flash seguem fora, com OK do
  Deivison.
