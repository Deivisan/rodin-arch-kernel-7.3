# Build — rodin-arch-kernel-7.3

> **NAO-FLASHABLE, HW=0.** Compilar aqui gera `Image` + DTB para prova
> offline (CI/QEMU). Não gera `boot.img`, não é pacote flashável e
> **não** deve ser gravado no aparelho.

## Resposta curta

**Clonar só este repo compila do começo ao fim.** Nenhum outro
repositório é necessário. Este repo contém o overlay rodin (DTS,
defconfig, drivers MT6899, bindings, checkers, scripts e a série de
patches); na primeira compilação o script baixa a árvore upstream
pinada e aplica o overlay sobre ela. Ou seja:

```
1 clone + 1 download automático pinado + toolchain do sistema = build completo
```

Precisa de **internet na primeira compilação** (download da árvore) e
da toolchain instalada. Depois do primeiro fetch, a árvore fica em
`.kernel-tree/` e os builds seguintes reaproveitam sem baixar de novo.

## O que vem de fora

### Árvore upstream pinada (download automático)

`scripts/ci/mini-build.sh` faz fetch raso de um commit exato:

- Versão: **Linux v7.3.11**
- Commit pinado: `5e357b17c0c27529e0b1b9f1cf9abac3050b4d6f`
- Origem padrão: `https://github.com/gregkh/linux.git`
  (sobrescrevível com `KERNEL_URL`)
- Destino: `.kernel-tree/` (sobrescrevível com `KERNEL_TREE`);
  saída em `.kernel-out/` (sobrescrevível com `KERNEL_OUT`)
- A cada run o overlay rodin é reaplicado do zero sobre a árvore
  pinada; se `.kernel-tree/` já estiver no commit pinado, não baixa
  de novo.

Não é tarball nem submodule: é fetch git pinado por commit.

### Toolchain

Build é **clang/lld obrigatório** (o defconfig pede CFI, shadow call
stack e PAC-into-SCS, recursos clang-only; GCC reprova na guarda).
LLVM pinado por major **18** no CI.

**Debian/Ubuntu (apt)** — é o que o CI usa (ubuntu-24.04):

```bash
sudo apt-get install -y \
  gcc-aarch64-linux-gnu clang-18 lld-18 llvm-18 device-tree-compiler \
  bc flex bison libssl-dev libelf-dev qemu-system-arm binutils \
  make git python3 perl
```

**Arch Linux (pacman)** — equivalente para a distro alvo:

```bash
sudo pacman -S --needed \
  aarch64-linux-gnu-gcc clang lld llvm dtc \
  bc flex bison openssl libelf qemu-system-aarch64 binutils \
  make git python perl
```

No Arch o clang do sistema pode ser mais novo que o 18 do CI; nesse
caso rode sem `LLVM_SUFFIX`/`EXPECTED_LLVM_MAJOR` (o script aceita o
clang do PATH) — o resultado pode divergir do CI, que é a referência.

O preflight do `mini-build.sh` exige no PATH: `git`, `python3`,
`perl`, `dtc`, `fdtget`, `readelf`, `clang$LLVM_SUFFIX`,
`ld.lld$LLVM_SUFFIX`, `llvm-objcopy$LLVM_SUFFIX`,
`llvm-ar$LLVM_SUFFIX`, `llvm-nm$LLVM_SUFFIX` (sem sufixo no Arch;
`-18` no Debian/Ubuntu), além do `make` usado pelo build.
`ccache` é opcional (só com
`USE_CCACHE` ligado). `pahole` não é exigido.

Validação de bindings DT (só o job `ci-dtbs`, não a Image) usa
Python com hashes pinados em `scripts/ci/requirements-dtbs.txt`.

Nenhum firmware/blob vendor é necessário: tudo que tocaria hardware
nasce `disabled`, só `uart0` está `okay`.

## Receita

Debian/Ubuntu (clang/lld 18 pinados, como no CI):

```bash
git clone https://github.com/Deivisan/rodin-arch-kernel-7.3
cd rodin-arch-kernel-7.3

# instalar a toolchain apt (acima), depois:
LLVM_SUFFIX=-18 EXPECTED_LLVM_MAJOR=18 JOBS=4 bash scripts/ci/mini-build.sh
```

Arch Linux (clang do sistema, sem sufixo):

```bash
git clone https://github.com/Deivisan/rodin-arch-kernel-7.3
cd rodin-arch-kernel-7.3

# instalar a toolchain pacman (acima), depois:
JOBS=4 bash scripts/ci/mini-build.sh
```

Saída em `.kernel-out/`:

- `arch/arm64/boot/Image`
- `arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb`
- `System.map` e `.config`

O comando Debian/Ubuntu acima é o mesmo `mini-build.sh` que o
workflow `ci-build` executa em ubuntu-24.04 (o workflow ainda roda
o smoke QEMU da Image e confere os artefatos) — provado verde no
checkpoint de 27/12/2026 @04c4667, junto dos outros 6 workflows de CI
(guardas, testes-a, testes-b, dtbs, apply-check e qemu-smoke, que
boota a Image na machine `virt` até `Run /init`).

Scripts auxiliares:

```bash
bash scripts/build-rodin-dtb.sh            # só o DTB
bash scripts/qemu-smoke-rodin.sh --self-test
```

## Caminho offline

Depois do primeiro fetch, `.kernel-tree/` já contém a árvore pinada e
os builds seguintes não precisam de rede. Para uma máquina sem rede
desde o início, copie um espelho bare da árvore upstream e aponte
só o `KERNEL_URL` para ele (o script faz fetch do espelho para o
scratch `.kernel-tree/`):

```bash
# Debian/Ubuntu; no Arch, sem LLVM_SUFFIX/EXPECTED_LLVM_MAJOR
KERNEL_URL=/caminho/para/espelho-linux.git \
LLVM_SUFFIX=-18 EXPECTED_LLVM_MAJOR=18 JOBS=4 bash scripts/ci/mini-build.sh
```

> [!WARNING]
> **Nunca aponte `KERNEL_TREE` para o seu espelho nem para um
> checkout seu.** `KERNEL_TREE` é scratch destrutivo: o script roda
> `git checkout -f` + `git clean -fdx` nele a cada build, o que
> apaga alterações e arquivos não rastreados. O espelho entra só
> como fonte de fetch via `KERNEL_URL=/caminho/para/espelho.git`.

O espelho precisa conter o commit pinado
`5e357b17c0c27529e0b1b9f1cf9abac3050b4d6f` (v7.3.11).

## O que já está neste repo

- `arch/arm64/boot/dts/mediatek/mt6899-rodin.dts` + fragmentos
  `mt6899*.dtsi`
- `arch/arm64/configs/rodin_defconfig` (fonte única)
- Drivers MT6899 em `drivers/` e `sound/`, injetados na árvore
  pinada pelo overlay (`scripts/ci/inject_mt6899_overlay.py`)
- Bindings em `Documentation/devicetree/bindings/`
- Série de patches em `patches/rodin/` (apply-check no CI; o
  mini-build usa overlay de arquivos, não aplica a série)
- `scripts/` (mini-build, dtb, qemu-smoke, checkers fail-closed),
  `tests/`, `docs/` e os workflows em `.github/workflows/`
