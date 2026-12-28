# Build Image+DTB — série completa 0001–0112 (NAO-FLASHABLE)

Build real na maquina de build local, 2026-12-26 03:52–03:55 -03. HW=0, sem flash/reboot/UFS/merge.

## Fonte

- Árvore: worktree stage16 com a série 0001–0112 aplicada via `git am`
  (0105–0112 sobre a base 0104), HEAD `67a7944aefe796a32ff921e357cbd4bb17d7508f`.
- Patches 0113–0122 (enable gradual PROPOSTO) **não** entraram: só com gate + OK do Deivison.
- Toolchain: clang 23.1.7 + LLD 23.1.7, `ARCH=arm64 LLVM=1`, `-j12`, `nice -n 10`, sob flock de build pesado.

## Comando

```sh
make O=<out> ARCH=arm64 LLVM=1 rodin_73_defconfig
make O=<out> ARCH=arm64 LLVM=1 -j12 Image mediatek/mt6899-rodin.dtb
```

## Resultado

- `BUILD_RC=0`, tempo real 3m26s (user 29m07s, sys 3m11s), 1873 objetos `CC`.
- `Image`: 23.906.312 bytes, ARM64 boot executable, 4K pages,
  sha256 `21c972ab20d6b517007987f4c421f255aa7d24a854aeb5fa60a71271f634a5e0`.
- `mt6899-rodin.dtb`: 29.501 bytes,
  sha256 `c78308be128e28361c0331984da6143f291320a7a5d130bb7156227c329ae204`
  (idêntico ao DTB da lane apply 0105–0122: build reproduzível).
- Version string: `Linux version 7.3.11-rodin73-00112-g67a7944aefe7 ... # SMP PREEMPT`.
- `.config`: `CONFIG_ARCH_MEDIATEK=y`, `CONFIG_MEMCG=y`, `CONFIG_PSI=y`.
- Único warning: dtc `interrupts_property` em `/spmi@1cc04000/pmic@9/rtc`
  (`#interrupt-cells` size 8, esperado múltiplo de 12) — pré-existente na série.

## Limites honestos

- Prova offline de compilação/link apenas: nenhum boot (QEMU ou HW) nesta lane.
- Drivers mt6899 (clk/pinctrl) das lanes swarm ainda não linkados nesta árvore;
  a série 0001–0112 é a base, as lanes reais entram na consolidação.
- Artefatos ficam na maquina de build local (`muse-builds-nvme/73-image-0001-0112/`),
  não versionados. NAO-FLASHABLE até gates G1–G5 + OK explícito.
