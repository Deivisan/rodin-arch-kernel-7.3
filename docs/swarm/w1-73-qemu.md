# Lane w1-73-qemu — QEMU ≤60s, fail-closed, NAO-FLASHABLE

**NAO-FLASHABLE.** Este lane valida boot do kernel 7.3 em QEMU `virt`
(genérico, nunca a máquina do rodin/MT6899). Zero flash, zero fastboot,
zero reboot de aparelho, zero escrita em UFS/GPT/partição, zero push.
Passar aqui **não** autoriza gravar nada no POCO X7 Pro.

## Paths owned

- `lab/swarm/w1-73-qemu/**` — `check_qemu.py`, `manifest.example.json`,
  `fixtures/good.log`, `README.md`
- `docs/swarm/w1-73-qemu.md` — este documento
- `tests/test_swarm_w1_73_qemu.py` — ≥12 testes (22), unittest/pytest

## Contrato do checker (`lab/swarm/w1-73-qemu/check_qemu.py`)

Stdlib apenas. Exit `0` = PASS, `2` = FAIL. Fail-closed: qualquer item
ausente, ambíguo ou fora do contrato reprova; nada passa por omissão.

### Manifesto (JSON, chaves fechadas)

Obrigatório: `marker="NAO-FLASHABLE"`, `flashable=false` explícito,
`lane="w1-73-qemu"`, `kernel` + `kernel_sha256` (confere o hash real),
`initrd`; `dtb` opcional. Chave desconhecida ou `extra_qemu_args`
reprova — o argv QEMU é montado só pelo checker.

- `timeout_s`: numérico em **[1, 60]** (default 45). Acima de 60 reprova
  antes de qualquer execução; `run` usa esse valor como timeout duro do
  subprocesso e log parcial de timeout também reprova.
- `machine="virt"` apenas; `cpu` ∈ {cortex-a72, cortex-a53, max, host};
  `memory_mib` ∈ [256, 4096]; `smp` ∈ [1, 8].
- Artefatos: arquivo regular, não-symlink, não-vazio, ≤256 MiB.
  Basenames flasháveis (`boot.img`, `vbmeta.img`, `vendor_boot.img`,
  `super.img`, `dtbo.img`, `init_boot.img`, `recovery.img`,
  `preloader.bin`), device nodes (`/dev/...`) e tokens como `fastboot`,
  `flash`, `mtkclient`, `/dev/block`, `dd if=` em qualquer campo
  reprovam.
- `cmdline` de uma linha, sem token proibido, com `console=ttyAMA0`
  (sem console capturável não há prova de boot → FAIL).

### Argv QEMU (fechado)

`qemu-system-aarch64 -machine virt -cpu <cpu> -m <MiB> -smp <n>
-nographic -no-reboot -kernel <Image> -initrd <initrd> -append <cmdline>
-net none -serial stdio -monitor none [-dtb <dtb>]`

Sem `-drive/-hda/-sd/-pflash/-bios/-device`: não há disco, rede nem
firmware gravável neste lane. Binário com outro nome reprova; QEMU
ausente do PATH reprova (nunca PASS presumido).

### Log de boot

- Cabeçalho `NAO-FLASHABLE` nas 5 primeiras linhas (o modo `run` o
  escreve); log vazio, binário (NUL), não-UTF8 ou >8 MiB reprova.
- Marcos obrigatórios **nesta ordem**: `Linux version 7.3` →
  `Kernel command line:` → `Run /init as init process` →
  sentinela `W1-73-QEMU-OK` (exatamente 1×, emitida pelo `/init` do
  initramfs de teste antes do poweroff).
- Reprova mesmo com marcos: `Kernel panic`, `Oops`, `BUG:`,
  `Call trace:`, `Unable to mount root fs`, `No working init found`,
  watchdog bite/timeout, `Internal error:`, RCU stall, hung task.
- `--elapsed` (quando informado) deve ser ≤ `timeout_s` e ≤60s.

## Uso

```sh
# só montar/conferir o argv, sem executar
python3 lab/swarm/w1-73-qemu/check_qemu.py argv  --manifest manifest.json
# executar (teto <=60s) e checar o log gerado
python3 lab/swarm/w1-73-qemu/check_qemu.py run   --manifest manifest.json --log boot.log
# checar um log já capturado
python3 lab/swarm/w1-73-qemu/check_qemu.py check --manifest manifest.json --log boot.log --elapsed 12.3
# testes (sem QEMU instalado, sem rede)
python3 -m unittest discover -s tests -p 'test_swarm_w1_73_qemu.py' -v
```

## Limites honestos

- `fixtures/good.log` é sintético: prova o checker, não prova boot real.
  Boot real exige `Image` 7.3 + initramfs com `/init` emitindo a
  sentinela, e `qemu-system-aarch64` instalado na máquina de build
  (ausente no ambiente de orquestração em 2026-12-26; rodar na maquina de build local).
- QEMU `virt` não valida DTS/drivers do rodin (display, UFS, modem,
  áudio): é smoke de kernel genérico + initramfs, nada além disso.
- Sem push a partir deste staging; integração é decisão do orquestrador.
