# Lane w3-73-qemu3 — bundle QEMU virt 7.3, fail-closed, NAO-FLASHABLE

**NAO-FLASHABLE. HW = 0%. `probe_mt6899_proven=false` em todo veredito.**
Zero flash/fastboot/reboot de aparelho, zero escrita em UFS/GPT/partição,
zero push a partir deste staging. Passar aqui **não** autoriza gravar
nada no POCO X7 Pro (rodin/MT6899) nem prova probe de driver algum.

## Paths owned

- `lab/swarm/w3-73-qemu3/**` — `check_qemu3.py`, `README.md`,
  `manifest.example.json`, `fixtures/{good.log,virt.dts,rodin.dts,virt-adaptado.dts}`
- `docs/swarm/w3-73-qemu3.md` — este documento
- `tests/test_swarm_w3_73_qemu3.py` — 25 testes (≥12), unittest/pytest

## Por que w3 (além do smoke básico)

O smoke em `virt` com `-dtb` do rodin produz log vazio
deterministicamente: console (mt6577-uart @0x11001000), GICv3, CPUs e
memória são de outra máquina. E um DT casado com a virt mas com nós
`mediatek,mt6899*` enxertados gera risco de falso PASS — o marker sai,
mas clocks leriam MMIO não emulado. O mecanismo nomeado: o DT rodin
aponta GICv3 @0x0c400000 e mt6577-uart @0x11001000, que a `virt` não
emula (GICv2 @0x08000000, PL011 @0x09000000) — falha de irqchip
(`gic_of_init`/sem interrupt controller) e/ou log vazio são o
resultado **esperado** de `mt6899-rodin.dtb` na `virt`, nunca prova
de DT. Smoke `virt` usa o DTB gerado pela `virt` e **não credita
célula DT rodin** (`dt_rodin_credited=false`,
`dtb_source="virt-generated"` em todo veredito; log com falha de GIC
ou model/compat rodin + sentinela reprova nomeado
`GIC_OF_INIT_FALHA_DT_RODIN_NA_VIRT`/`DT_RODIN_NAO_CREDITADO`,
lane05). Esta lane fecha os dois furos num
gate offline único, antes de qualquer run gastar tempo:

1. **Manifesto fechado** (chave desconhecida reprova): obrigatórios
   `marker="NAO-FLASHABLE"`, `flashable=false`, `authorizes_flash=false`,
   `probe_mt6899_proven=false`, `hw_proof_percent=0`,
   `lane="w3-73-qemu3"`, `kernel`+`initrd` com SHA-256 conferido contra
   o arquivo real. `extra_qemu_args` proibido: o argv é do checker.
2. **Teto duro 60s**: `timeout_s` ∈ [1,60] (default 45);
   `--elapsed` > `timeout_s` ou > 60 reprova. Log vazio =
   `INCONCLUSIVE_ZERO_BYTES`, nunca PASS nem prova de DT/probe.
3. **Argv fechado**: `qemu-system-aarch64 -machine virt,accel=tcg
   -cpu <allowlist> -m <MiB> -smp <n> -nographic -no-reboot -kernel
   <Image> -initrd <initrd> -append <cmdline> -net none -serial stdio
   -monitor none`. Sem `-dtb/-drive/-pflash/-bios/-device/-netdev`:
   smoke canônico usa o DT gerado pela própria virt.
4. **Gate de DT** (`dt_mode`): `none` (canônico), `virt_dts` (DTS texto
   tem que casar com a virt: PL011 `ttyAMA0` @0x09000000, GICv2
   @0x08000000, nº de CPUs = `smp`, memória = 0x40000000+`memory_mib`;
   mismatch nomeado `CONSOLE/GIC/CPU/MEM_MISMATCH` = REJECTED) ou
   `diagnostic_dts` (virt + nós mt6899/rodin: roda como diagnóstico,
   teto `DIAGNOSTIC_ONLY` mesmo com marker). DT adaptado em `virt_dts`
   = `FALSE_PASS_RISK`. DTB binário sempre reprova (não verificável
   offline sem fonte). `dt_path`+`dt_sha256` conferidos como artefato.
5. **Artefatos**: arquivo regular, não-symlink, não-vazio, ≤256 MiB;
   basenames flasháveis (`boot.img`, `vbmeta.img`, …), device nodes e
   tokens (`fastboot`, `flash`, `mtkclient`, `/dev/block`, `dd if=`, …)
   reprovam em qualquer campo. `cmdline` só da allowlist
   (`console=ttyAMA0`, `earlycon=pl011,0x09000000`, `loglevel=`,
   `rdinit=/init`, `init=/init`, `panic=`), com `console=ttyAMA0`.
6. **Log**: cabeçalho `NAO-FLASHABLE lane=w3-73-qemu3` nas 5 primeiras
   linhas; marcos nesta ordem `Linux version 7.3` →
   `Kernel command line:` → `Run /init as init process` → sentinela
   `W3-73-QEMU3-OK` (exatamente 1×); `Kernel panic`/`Oops`/`BUG:`/
   `Call trace:`/rootfs/init/RCU stall/hung task/watchdog reprovam
   mesmo com marcos. Log binário (NUL), não-UTF8 ou >8 MiB reprova.

## Vereditos / exit codes

| Veredito | Exit | Significado |
|---|---|---|
| `PASS_QEMU_ONLY` | 0 | kernel 7.3 + initramfs em emulação virt; nada de HW |
| `DIAGNOSTIC_ONLY` | 3 | DT adaptado mt6899; marker ≠ probe; CI não trata como PASS |
| FAIL | 2 | qualquer ausência/ambiguidade/mismatch (fail-closed) |

O checker **não executa QEMU**: valida manifesto+argv+DT+log capturado.
Quem roda o QEMU (máquina de build, teto ≤60s) entrega o log com o
cabeçalho; sem log íntegro não há PASS presumido.

## Uso

```sh
python3 lab/swarm/w3-73-qemu3/check_qemu3.py argv  --manifest manifest.json
python3 lab/swarm/w3-73-qemu3/check_qemu3.py check --manifest manifest.json \
    --log boot.log --elapsed 12.3
python3 -m unittest discover -s tests -p 'test_swarm_w3_73_qemu3.py' -v
```

## Limites honestos

- Fixtures são sintéticas: provam o checker, não boot real. Boot real
  exige `Image` 7.3 + initramfs cujo `/init` emite a sentinela, rodado
  onde houver `qemu-system-aarch64` (ausente na VM em 2026-12-26).
- QEMU `virt` não valida DTS/drivers do rodin (display, UFS, modem,
  áudio, clocks mt6899): probe de verdade é só em HW com OK explícito
  do Deivison, ou modelo de máquina mt6899 — que o QEMU não tem.
- Parser de DTS é estrutural sobre texto (fixtures/fonte); não substitui
  `dtc` nem valida semântica completa do DT.
