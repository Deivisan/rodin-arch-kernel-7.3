#!/bin/bash
# mini-build real 7.3 rodin - NAO-FLASHABLE, HW=0.
# Fail-closed: qualquer etapa que falhar derruba o job (set -euo pipefail,
# nenhum mascaramento de rc). Prova tres coisas na arvore pinada:
#   1. rodin_defconfig resolve no Kconfig real (simbolo descartado = FAIL)
#   1b. .config resolvido passa na allowlist/deny (simbolo ausente do
#      defconfig que liga por default/select = FAIL, lane1808/1814)
#   2. objetos reais compilam (8250_mtk, mtk_wdt, xsphy,
#      clk-mt6899, pinctrl-mt6899, spi-mt65xx + touch spi1
#      goodix_berlin_spi/focaltech-ft3683g =m; no DTS disabled)
#      clk-mt6899, pinctrl-mt6899, phy-mtk-mipi-dphy/tx-pll
#      mt6899 via single-target com simbolo OFF: prova de
#      compilacao sem registrar driver nem tocar HW)
#      audio mt6899-afe/mt6368-codec/aw882xx-amp idem
#      compile-only (SOUND/SND/SND_SOC off, descida no
#      inject, sem link no Image nem .ko, zero playback)
#   3. clk/pinctrl MT6899 =y linkam no Image (simbolos no System.map,
#      nenhum .ko): registro apenas, nos DTS disabled, sem probe
#   4. mt6899-rodin.dtb compila via dtc do kernel e so uart0 esta okay
#   5. checkpatch.pl --strict no DTS e nos drivers MT6899
#   6. drivers latentes (sem prova/HW): fonte/fragmentos existem,
#      obj- casa com a fonte, simbolo sem default e desligado no
#      defconfig e no .config, checkpatch --strict; nada e copiado
#      p/ a arvore nem compilado (habilitar exige prova + OK)
# Compila Image offline; nao gera boot.img, nao flasha nada.
set -euo pipefail

PIN="5e357b17c0c27529e0b1b9f1cf9abac3050b4d6f" # v7.3.11
KERNEL_URL="${KERNEL_URL:-https://github.com/gregkh/linux.git}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
TREE="${KERNEL_TREE:-$ROOT/.kernel-tree}"
OUT="${KERNEL_OUT:-$ROOT/.kernel-out}"
DEFCONFIG="$ROOT/arch/arm64/configs/rodin_defconfig"
DTS="$ROOT/arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
JOBS="${JOBS:-$(nproc)}"
# fail-closed: JOBS invalido e FAIL, nao clamp silencioso (abc/0/-1 passavam)
case "$JOBS" in ''|*[!0-9]*) echo "FAIL JOBS nao-inteiro: '$JOBS'" >&2; exit 1;; esac
# Teto padrão 12 (local build machine/CI GitHub); runner Modal 64 declara
# JOBS_TETO=64 explicitamente. Teto inválido/>128 = FAIL, sem clamp.
JOBS_TETO="${JOBS_TETO:-12}"
case "$JOBS_TETO" in ''|*[!0-9]*) echo "FAIL JOBS_TETO nao-inteiro: '$JOBS_TETO'" >&2; exit 1;; esac
if [ "$JOBS_TETO" -lt 1 ] || [ "$JOBS_TETO" -gt 128 ]; then
	echo "FAIL JOBS_TETO fora de 1..128: $JOBS_TETO" >&2; exit 1
fi
if [ "$JOBS" -lt 1 ] || [ "$JOBS" -gt "$JOBS_TETO" ]; then
	echo "FAIL JOBS fora de 1..$JOBS_TETO: $JOBS" >&2; exit 1
fi
# TREE/OUT sao scratch destrutivo (checkout -f/clean abaixo): nunca ROOT/HOME//.
for d in "$TREE" "$OUT"; do
	case "$d" in /|"$ROOT"|"$HOME"|"$ROOT/"|"$HOME/")
		echo "FAIL: TREE/OUT perigoso: $d" >&2; exit 1;; esac
done
# LLVM: defconfig pede CFI/SHADOW_CALL_STACK/UNWIND_PATCH_PAC_INTO_SCS
# (clang-only); com GCC os simbolos sao descartados e a guarda reprova
# (build4). CI pina LLVM_SUFFIX=-18 + EXPECTED_LLVM_MAJOR=18; local sem
# suffix usa clang/ld.lld do PATH (LLVM=1). Suffix/major invalidos ou
# divergentes = FAIL antes de qualquer fetch/build (nada de fallback GCC).
LLVM_SUFFIX="${LLVM_SUFFIX:-}"
case "$LLVM_SUFFIX" in
''|-[0-9]|-[0-9][0-9]) ;;
*) echo "FAIL LLVM_SUFFIX invalido: '$LLVM_SUFFIX' (esperado '' ou -NN)" >&2; exit 1;;
esac
EXPECTED_LLVM_MAJOR="${EXPECTED_LLVM_MAJOR:-}"
case "$EXPECTED_LLVM_MAJOR" in
''|*[!0-9]*) [ -z "$EXPECTED_LLVM_MAJOR" ] || { echo "FAIL EXPECTED_LLVM_MAJOR nao-inteiro: '$EXPECTED_LLVM_MAJOR'" >&2; exit 1; };;
esac
if [ -n "$LLVM_SUFFIX" ]; then
	suffix_major="${LLVM_SUFFIX#-}"
	if [ -n "$EXPECTED_LLVM_MAJOR" ] && [ "$EXPECTED_LLVM_MAJOR" != "$suffix_major" ]; then
		echo "FAIL LLVM_SUFFIX=$LLVM_SUFFIX != EXPECTED_LLVM_MAJOR=$EXPECTED_LLVM_MAJOR" >&2; exit 1
	fi
	EXPECTED_LLVM_MAJOR="$suffix_major"
fi
for tool in git python3 perl dtc fdtget readelf gcc g++ "clang$LLVM_SUFFIX" "ld.lld$LLVM_SUFFIX" "llvm-objcopy$LLVM_SUFFIX" "llvm-ar$LLVM_SUFFIX" "llvm-nm$LLVM_SUFFIX"; do
	command -v "$tool" >/dev/null || { echo "FAIL preflight: $tool ausente" >&2; exit 1; }
done
# Prova link host ANTES do build: gcc/g++ + -fuse-ld=bfd tem que
# linkar e rodar (regressao ff917a2: collect2 sem ld no fixdep).
# Executavel sozinho nao prova crtbeginS.o: na D8 o clang-18 host
# morria no -shared/crtbeginS e so aparecia no meio do build, entao
# gcc E g++ linkam executavel + -shared aqui, fail-closed. Sem
# ld.bfd/ld o -fuse-ld=bfd morre obscuro no collect2: nomear cedo.
# HOSTLDFLAGS=-fuse-ld=bfd e so do ramo HOSTCC=gcc/HOSTCXX=g++
# (MAKE abaixo); o alvo clang/ld.lld$LLVM_SUFFIX nao recebe a flag.
if ! command -v ld.bfd >/dev/null && ! command -v ld >/dev/null; then
	echo "FAIL preflight: ld.bfd/ld ausente p/ HOSTLDFLAGS=-fuse-ld=bfd (HOSTCC=gcc); instale binutils" >&2; exit 1
fi
for crt in "$(gcc -print-file-name=crtbeginS.o)" "$(g++ -print-file-name=crtbeginS.o)"; do
	[ -f "$crt" ] || { echo "FAIL preflight: crtbeginS.o ausente: $crt (gcc/g++ host nao linka -shared)" >&2; exit 1; }
done
host_tmp="$(mktemp -d)"; trap 'rm -rf "$host_tmp"' EXIT
printf '#include <stdio.h>\nint main(void){puts("hostcc-ok");return 0;}\n' >"$host_tmp/h.c"
gcc -O2 -Wall -Werror -fuse-ld=bfd "$host_tmp/h.c" -o "$host_tmp/h" || { echo "FAIL preflight: gcc host nao linka com -fuse-ld=bfd" >&2; exit 1; }
[ "$("$host_tmp/h")" = "hostcc-ok" ] || { echo "FAIL preflight: binario host gcc nao roda" >&2; exit 1; }
gcc -O2 -Wall -Werror -fPIC -shared -fuse-ld=bfd "$host_tmp/h.c" -o "$host_tmp/libh.so" || { echo "FAIL preflight: gcc host nao linka -shared com -fuse-ld=bfd (crtbeginS)" >&2; exit 1; }
test -s "$host_tmp/libh.so" || { echo "FAIL preflight: -shared gcc host vazio (crtbeginS)" >&2; exit 1; }
printf '#include <cstdio>\nint main(){std::puts("hostcxx-ok");return 0;}\n' >"$host_tmp/h.cpp"
g++ -O2 -Wall -Werror -fuse-ld=bfd "$host_tmp/h.cpp" -o "$host_tmp/hpp" || { echo "FAIL preflight: g++ host nao linka com -fuse-ld=bfd" >&2; exit 1; }
[ "$("$host_tmp/hpp")" = "hostcxx-ok" ] || { echo "FAIL preflight: binario host g++ nao roda" >&2; exit 1; }
g++ -O2 -Wall -Werror -fPIC -shared -fuse-ld=bfd "$host_tmp/h.cpp" -o "$host_tmp/libhpp.so" || { echo "FAIL preflight: g++ host nao linka -shared com -fuse-ld=bfd (crtbeginS)" >&2; exit 1; }
test -s "$host_tmp/libhpp.so" || { echo "FAIL preflight: -shared g++ host vazio (crtbeginS)" >&2; exit 1; }
rm -rf "$host_tmp"; trap - EXIT
echo "preflight HOSTCC/HOSTCXX gcc/g++ -fuse-ld=bfd OK (executavel + -shared/crtbeginS; alvo clang/ld.lld$LLVM_SUFFIX intacto)"
if [ -n "$EXPECTED_LLVM_MAJOR" ]; then
	for tool in "clang$LLVM_SUFFIX" "ld.lld$LLVM_SUFFIX"; do
		ver="$("$tool" --version | head -n 1)"
		major="$(printf '%s\n' "$ver" | sed -nE 's/.*(version |LLD )([0-9]+)[.].*/\2/p')"
		if [ -z "$major" ] || [ "$major" != "$EXPECTED_LLVM_MAJOR" ]; then
			echo "FAIL toolchain: $tool major '$major' != pinado $EXPECTED_LLVM_MAJOR ($ver)" >&2; exit 1
		fi
		echo "toolchain pinado OK: $ver"
	done
fi
# IIO estrangeiro (CROS_EC/ST_MAGN/KUNIT): pin off no defconfig sem
# gate some em silencio (guarda generica aceita not-set ausente) e o
# fragmento sensorhub nao espelhava; CROS_EC core ja e =y, entao so
# o IIO separa esses drivers de ligarem. Linha tem que existir nos 2.
for sym in IIO_CROS_EC_SENSORS_CORE IIO_CROS_EC_SENSORS \
	IIO_CROS_EC_LIGHT_PROX IIO_CROS_EC_BARO IIO_ST_MAGN_3AXIS \
	IIO_FORMAT_KUNIT_TEST; do
	for cfg in "$DEFCONFIG" \
		"$ROOT/arch/arm64/configs/rodin-73-scp-sensorhub.config"; do
		grep -qxF "# CONFIG_$sym is not set" "$cfg" ||
			{ echo "FAIL defconfig: pin IIO estrangeiro ausente: $sym em $cfg" >&2; exit 1; }
	done
done
# Remover CFI/SCS do defconfig p/ "passar no GCC" e regressao, nao fix.
for sym in CONFIG_CFI=y CONFIG_SHADOW_CALL_STACK=y CONFIG_UNWIND_PATCH_PAC_INTO_SCS=y; do
	grep -qxF "$sym" "$DEFCONFIG" || { echo "FAIL defconfig: $sym ausente (clang-only, nao remover)" >&2; exit 1; }
done
grep -qxF "CONFIG_COMMON_CLK_MT6899=y" "$DEFCONFIG" || { echo "FAIL defconfig: COMMON_CLK_MT6899=y ausente (nao =m)" >&2; exit 1; }
grep -qxF "CONFIG_PINCTRL_MT6899=y" "$DEFCONFIG" || { echo "FAIL defconfig: PINCTRL_MT6899=y ausente (nao =m)" >&2; exit 1; }
# Touch spi1 CS0 dual-source module-only: =y ligaria probe no boot
# no GPIO9 que storma; ausente = objeto nunca compilado (furo).
for sym in CONFIG_SPI_MT65XX=m CONFIG_TOUCHSCREEN_GOODIX_BERLIN_SPI=m \
		CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m; do
	grep -qxF "$sym" "$DEFCONFIG" || { echo "FAIL defconfig: $sym ausente (touch spi1 module-only)" >&2; exit 1; }
done
# AW21024: =m prova compilacao sem probe (DTS disabled); =y/ausente = FAIL.
grep -qxF "CONFIG_LEDS_AW21024=m" "$DEFCONFIG" || { echo "FAIL defconfig: LEDS_AW21024=m ausente" >&2; exit 1; }
# GPU Mali-G720 disabled sem providers GPUEB/gpufreq: Panthor/Panfrost
# =m nao compila aqui (sem alvo modules) e viraria claim sem objeto.
for sym in "CONFIG_DRM_PANTHOR=m" "# CONFIG_DRM_PANFROST is not set"; do
	grep -qxF "$sym" "$DEFCONFIG" || { echo "FAIL defconfig: $sym ausente (GPU disabled, nao religar sem providers+objeto)" >&2; exit 1; }
# SCP/sensorhub fail-closed: remoteproc e driver MT6899 pinados off.
done
for sym in REMOTEPROC MTK_SCP MTK_SCP_MT6899 IIO; do
	grep -qxF "# CONFIG_$sym is not set" "$DEFCONFIG" || { echo "FAIL defconfig: CONFIG_$sym nao pinado off (SCP/sensorhub)" >&2; exit 1; }
done
# cpufreq-hw: sem =m explicito o alvo .o explicito compila mesmo com
# simbolo off e o CI fica verde sem provar config/driver local.
grep -qxF "CONFIG_ARM_MEDIATEK_CPUFREQ_HW=m" "$DEFCONFIG" || { echo "FAIL defconfig: ARM_MEDIATEK_CPUFREQ_HW=m ausente" >&2; exit 1; }
# Sensores IIO atras do SCP (LSM6DSVQ/QMC6308/TSL2522): sem no AP e
# sem port tinysys/hf, todo driver upstream da peca fica pinado off.
# A guarda generica abaixo aceita not-set ausente do .config, entao
# pin removido passaria em silencio; aqui a linha tem que existir.
for sym in IIO IIO_BUFFER IIO_KFIFO_BUF IIO_ST_LSM6DSX \
	IIO_ST_LSM6DSX_I2C IIO_ST_LSM6DSX_SPI IIO_ST_LSM6DSX_I3C \
	QMC6308 TSL2772; do
	grep -qxF "# CONFIG_$sym is not set" "$DEFCONFIG" ||
		{ echo "FAIL defconfig: pin IIO ausente: $sym (sensor atras do SCP, nao armar)" >&2; exit 1; }
# Efuse/nvmem/LVTS (lane1790): pin duro, nao auto-referente. O loop
# de resolucao abaixo so confere as linhas que o defconfig traz:
# trocar "# CONFIG_NVMEM is not set" por "=y" passaria nele. Sem
# provider efuse descrito/medido, ligar nvmem/LVTS e regressao.
done
for sym in "# CONFIG_NVMEM is not set" \
	"# CONFIG_NVMEM_MTK_EFUSE is not set" \
	"# CONFIG_MTK_LVTS_THERMAL is not set" \
	"# CONFIG_MTK_MT6899_LVTS_THERMAL is not set"; do
	grep -qxF "$sym" "$DEFCONFIG" || { echo "FAIL defconfig: pin efuse/nvmem/LVTS ausente: $sym" >&2; exit 1; }
done
# GPU estrangeira off (lane1929/1917): rodin e Mali-G720 Valhall,
# PANTHOR=m preservado; apagar pin ou ressuscitar = FAIL pre-fetch.
for sym in "# CONFIG_DRM_ETNAVIV is not set" "# CONFIG_DRM_LIMA is not set" "# CONFIG_DRM_NOUVEAU is not set" "# CONFIG_DRM_PANFROST is not set" "CONFIG_DRM_PANTHOR=m" "# CONFIG_RODIN_MT6899_GPU is not set"; do
	grep -qxF "$sym" "$DEFCONFIG" || { echo "FAIL defconfig: pin GPU ausente: $sym" >&2; exit 1; }
done
# GPU skeleton compile-only: checkers existiam orfaos (mini-build
# nao chamava); flip do no, Panfrost ou elo do objeto removido
# passava verde. Panthor nunca Panfrost (CSF != JM), HW=0.
python3 "$ROOT/scripts/check-rodin-gpu-mali-disabled.py"
python3 "$ROOT/scripts/check-rodin-gpu-driver-build.py" --root "$ROOT"
# Cadeia patch Panthor: .data da entrada mt6899 no 0003 trocado por
# NULL (SHA regenerado) passava em todos os gates GPU; HW=0.
python3 "$ROOT/scripts/check-rodin-gpu-panthor-patch.py" --root "$ROOT"

# UART0 e o unico periferico status=okay (serial@11001000): driver e
# console tem que ser built-in. Sem pin, =m/not-set/ausente passava no
# loop generico de sobrevivencia (a linha casa com o .config) e o
# Image saia sem console ttyS0/earlycon com CI verde -- objeto
# explicito 8250_mtk.o compila mesmo =m. Mesmo padrao dos pins
# CFI/clk/pinctrl acima.
for sym in CONFIG_SERIAL_8250=y CONFIG_SERIAL_8250_CONSOLE=y \
	CONFIG_SERIAL_8250_MT6577=y CONFIG_SERIAL_OF_PLATFORM=y; do
	grep -qxF "$sym" "$DEFCONFIG" || { echo "FAIL defconfig: $sym ausente (uart0 built-in, nao =m)" >&2; exit 1; }
done
# console=ttynull (heranca do seed arm64) anula o console ttyS0 do
# chosen no fallback sem bootargs, e CMDLINE_FORCE ignora o
# chosen/bootargs inteiro (earlycon mtk8250 + console=ttyS0).
if grep -qE '^CONFIG_CMDLINE=.*console=ttynull' "$DEFCONFIG"; then
	echo "FAIL defconfig: console=ttynull anula console uart0" >&2; exit 1
fi
if grep -qxF "CONFIG_CMDLINE_FORCE=y" "$DEFCONFIG"; then
	echo "FAIL defconfig: CMDLINE_FORCE ignora chosen uart0" >&2; exit 1
fi
# Block/loop/dm: a guarda de sobrevivencia abaixo so confere linha
# PRESENTE no defconfig; remover BLK_DEV_LOOP/DM_VERITY (ou rebaixar
# =y p/ =m) passava verde e o Image saia sem loop/verity. Pin exato
# aqui, igual CFI/clk/pinctrl. Sem UFS/MMC (lanes proprias, DTS
# storage disabled): isto e so block generico + dm, zero escrita.
for sym in CONFIG_BLK_DEV_LOOP=y CONFIG_BLK_DEV_LOOP_MIN_COUNT=16 \
	CONFIG_BLK_DEV_RAM=y CONFIG_BLK_DEV_UBLK=y \
	CONFIG_BLK_DEV_DM=y CONFIG_DM_CRYPT=y CONFIG_DM_SNAPSHOT=y \
	CONFIG_DM_VERITY=y CONFIG_DM_VERITY_FEC=y \
	CONFIG_ZRAM=m CONFIG_BLK_DEV_NBD=m CONFIG_VIRTIO_BLK=m \
	CONFIG_BLK_DEV_MD=m CONFIG_DM_MIRROR=m CONFIG_DM_ZERO=m; do
	grep -qxF "$sym" "$DEFCONFIG" || { echo "FAIL defconfig: $sym ausente/alterado (pin block/loop/dm, nao remover nem rebaixar)" >&2; exit 1; }
done

# Host virt fail-closed (lane1809): EL2/hyp nao provado (HW=0, GIC sem
# ITS) => nada de KVM/pKVM/Xen/vhost/stage2-debugfs na Image; guest
# virtio do smoke QEMU nao depende disso. Religar exige prova de EL2.
for sym in VIRTUALIZATION KVM PTDUMP_STAGE2_DEBUGFS XEN XEN_GNTDEV \
		XEN_GRANT_DEV_ALLOC VHOST_VSOCK PARAVIRT_TIME_ACCOUNTING; do
	grep -qxF "# CONFIG_$sym is not set" "$DEFCONFIG" || {
		echo "FAIL defconfig: host-virt CONFIG_$sym nao esta off explicito" >&2
		exit 1
	}
done
if grep -q 'kvm-arm[.]mode=' "$DEFCONFIG"; then
	echo "FAIL defconfig: kvm-arm.mode= sem EL2 provado" >&2; exit 1
fi
# HID/input-USB (lane1810): default y omitidos do savedefconfig; o
# loop abaixo so confere linha presente, deletar a linha ou desligar
# USB_HID/HID_GENERIC passava verde (HID_* especializados dependem
# so de HID) com teclado/mouse USB mortos. Pin anti-delecao aqui;
# espelho fragmento<->defconfig no checker USB invocado abaixo.
for sym in CONFIG_INPUT=y CONFIG_HID_SUPPORT=y CONFIG_HID=y CONFIG_HID_GENERIC=y CONFIG_USB_HID=y; do
	grep -qxF "$sym" "$DEFCONFIG" || { echo "FAIL defconfig: $sym ausente (HID/input-USB fail-closed, nao remover/desligar)" >&2; exit 1; }
# TypeC-PD fail-closed: sem no tcpc/typec no DTS (MT6375 so
# chg/gauge disabled); pin removido/regressao = FAIL pre-build,
# nao so na sobrevivencia do .config. TYPEC=y (classe) fica.
done
for sym in TYPEC_TCPM TYPEC_TCPCI TYPEC_RT1711H TYPEC_TCPCI_MAXIM \
	TYPEC_FUSB302 TYPEC_UCSI UCSI_CCG TYPEC_TPS6598X TYPEC_HD3SS3220 \
	TYPEC_MUX_FSA4480 TYPEC_MUX_GPIO_SBU TYPEC_MUX_IT5205 \
	TYPEC_MUX_NB7VPQ904M TYPEC_MUX_PS883X TYPEC_MUX_PTN36502 \
	TYPEC_MUX_WCD939X_USBSS TYPEC_DP_ALTMODE; do
	grep -qxF "# CONFIG_$sym is not set" "$DEFCONFIG" || { echo "FAIL defconfig: CONFIG_$sym sem pin fail-closed TypeC-PD (sem tcpc no DTS)" >&2; exit 1; }
# Netfilter (lane1818): xtables/conntrack sem NF_TABLES/NAT e
# firewall morto (sem tabela filter/nat, nft/iptables-nft fora).
# Core nft+compat+NAT =y obrigatorio; legacy/helpers pinados off.
done
for sym in CONFIG_BRIDGE_NETFILTER=y CONFIG_NF_NAT=y \
	CONFIG_NF_NAT_MASQUERADE=y CONFIG_NF_TABLES=y \
	CONFIG_NF_TABLES_INET=y CONFIG_NFT_CT=y CONFIG_NFT_MASQ=y \
	CONFIG_NFT_NAT=y CONFIG_NFT_REJECT=y CONFIG_NFT_COMPAT=y \
	CONFIG_NETFILTER_XT_TARGET_MASQUERADE=y; do
	grep -qxF "$sym" "$DEFCONFIG" || { echo "FAIL defconfig: $sym ausente (netfilter sem frontend/NAT)" >&2; exit 1; }
done
for sym in NETFILTER_XTABLES_LEGACY IP_NF_IPTABLES_LEGACY \
	IP6_NF_IPTABLES_LEGACY NF_CONNTRACK_AMANDA NF_CONNTRACK_FTP \
	NF_CONNTRACK_H323 NF_CONNTRACK_IRC NF_CONNTRACK_NETBIOS_NS \
	NF_CONNTRACK_PPTP NF_CONNTRACK_SANE NF_CONNTRACK_TFTP; do
	grep -qxF "# CONFIG_$sym is not set" "$DEFCONFIG" || { echo "FAIL defconfig: CONFIG_$sym nao pinado off (legacy/helper)" >&2; exit 1; }
done
# Hwmon fail-closed: HWMON e menuconfig "default y" upstream
# (drivers/hwmon/Kconfig 7.3.11) e THERMAL_HWMON tambem
# (depends HWMON, default y, THERMAL=y): apagar o pin
# "# CONFIG_HWMON is not set" do defconfig ligava os dois no
# olddefconfig e o loop generico passava (linha ausente nao e
# conferida). Sem driver hwmon/sensor provado no rodin, o pin
# e obrigatorio e exato, como CFI/clk/pinctrl acima.
grep -qxF "# CONFIG_HWMON is not set" "$DEFCONFIG" || { echo "FAIL defconfig: pin HWMON not-set ausente (default y upstream religa hwmon+THERMAL_HWMON)" >&2; exit 1; }
# lane1821-preflight-inicio: pin removido = FAIL antes do fetch.
for pin in "# CONFIG_STAGING is not set" "# CONFIG_GREYBUS is not set" \
	"# CONFIG_GREYBUS_BEAGLEPLAY is not set" \
	"# CONFIG_ANDROID_BINDER_IPC is not set" \
	"# CONFIG_ANDROID_BINDER_IPC_RUST is not set" \
	"# CONFIG_ANDROID_BINDERFS is not set"; do
	grep -qxF "$pin" "$DEFCONFIG" || { echo "FAIL defconfig: pin lane1821 ausente: $pin" >&2; exit 1; }
done
if grep -qE "^CONFIG_(STAGING|GREYBUS|GREYBUS_BEAGLEPLAY|ANDROID_BINDER_IPC|ANDROID_BINDER_IPC_RUST|ANDROID_BINDERFS)=[ym]$" "$DEFCONFIG"; then
	echo "FAIL defconfig: staging/binder ligado no defconfig (lane1821)" >&2; exit 1
fi
# lane1821-preflight-fim

# EFI/ACPI fail-closed (lane1822): rodin e DT/LK, presenca UEFI/ACPI
# null (w9-efi9). EFI tem default y no arm64: apagar so o capsule
# manteria stub+runtime. Off explicito exigido e nenhum simbolo da
# familia ligado (capsule = escrita em firmware; ACPI compete c/ DT).
for sym in CONFIG_ACPI CONFIG_EFI CONFIG_EFI_STUB \
    CONFIG_EFI_CAPSULE_LOADER CONFIG_EFIVAR_FS CONFIG_FB_EFI; do
	grep -qxF "# $sym is not set" "$DEFCONFIG" || { echo "FAIL defconfig: $sym sem off explicito (EFI/ACPI fail-closed)" >&2; exit 1; }
done
if grep -qE '^CONFIG_(ACPI|EFI|EFIVAR)[A-Z0-9_]*=[ym]$|^CONFIG_[A-Z0-9_]*(_ACPI|_EFI)=[ym]$' "$DEFCONFIG"; then
	echo "FAIL defconfig: simbolo EFI/ACPI ligado (fail-closed)" >&2; exit 1
fi
# SPI estrangeiro fail-closed (lane1826): so spi1/2/3 mt6899-spi
# disabled existem; controlador/cliente SPI de outro SoC sem no
# tem que estar pinado off. Select que religue cai na guarda de
# sobrevivencia do .config abaixo ("is not set" violado = FAIL).
for sym in SPI_CADENCE_QUADSPI SPI_DESIGNWARE SPI_DW_DMA SPI_DW_MMIO SPI_MTK_NOR SPI_PL022 SPI_XILINX SPI_ZYNQMP_GQSPI SPI_SLAVE MMC_SPI CROS_EC_SPI TCG_TIS_SPI TCG_TIS_SPI_CR50; do
	grep -qxF "# CONFIG_$sym is not set" "$DEFCONFIG" || { echo "FAIL defconfig: SPI estrangeiro CONFIG_$sym sem pin off" >&2; exit 1; }
done
grep -qxF "CONFIG_SPI_MT65XX=m" "$DEFCONFIG" || { echo "FAIL defconfig: SPI_MT65XX=m ausente" >&2; exit 1; }
# LED estrangeiro (sem no DT rodin) ligado =m passava: so resolver
# no Kconfig nao prova que o chip existe no rodin. Pin off obrigatorio.
python3 "$ROOT/scripts/check-rodin-led-estrangeiro-disabled.py" --root "$ROOT"
# PCI estrangeiro: pin not-set exato, apagar/religar reprova (lane1841).
for sym in PCIE_ALTERA PCIE_ALTERA_MSI PCI_HOST_THUNDER_PEM PCI_HOST_THUNDER_ECAM PCI_XGENE PCIE_XILINX PCI_HISI PCIE_KIRIN PCIE_DW_PLAT_EP; do
	grep -qxF "# CONFIG_$sym is not set" "$DEFCONFIG" || { echo "FAIL defconfig: pin PCI estrangeiro ausente: $sym" >&2; exit 1; }
# Firmware estrangeiro (lane1857): rodin nao tem coreboot nem
# Chrome EC (sem no google,cros-ec no DTS); pin off exato no
# defconfig E no espelho seed-off, ausencia nao basta (default
# do seed religaria invisivel e o Kconfig resolveria = PASS).
done
for sym in GOOGLE_FIRMWARE GOOGLE_CBMEM GOOGLE_COREBOOT_TABLE \
	CHROME_PLATFORMS CROS_EC CROS_EC_I2C CROS_EC_RPMSG CROS_EC_SPI \
	CROS_KBD_LED_BACKLIGHT CROS_EC_CHARDEV KEYBOARD_CROS_EC \
	I2C_CROS_EC_TUNNEL EXTCON_USBC_CROS_EC PWM_CROS_EC; do
	grep -qxF "# CONFIG_$sym is not set" "$DEFCONFIG" || { echo "FAIL defconfig: CONFIG_$sym sem pin off (firmware estrangeiro)" >&2; exit 1; }
	grep -qxF "# CONFIG_$sym is not set" "$ROOT/arch/arm64/configs/seed-off.config" || { echo "FAIL seed-off: CONFIG_$sym sem pin off (firmware estrangeiro)" >&2; exit 1; }
done
# LED estrangeiro (sem no DT rodin): pin off nos 3 espelhos
# (defconfig/seed/fragmento) + nenhum fragmento ligando. So
# resolver no Kconfig nao prova que o chip existe no rodin, e pin
# so no defconfig ressuscitava na regeneracao a partir do seed.
python3 "$ROOT/scripts/check-rodin-led-estrangeiro-disabled.py" --root "$ROOT"
# Thermal default governor (lane1900): pin exato obrigatorio no
# defconfig; apagar pin + DEFAULT_GOV_FAIR_SHARE=y ligava
# fair_share via select sem violar pin nenhum (GOV_FAIR_SHARE so
# tinha pin em fragmento/checker orfao, fora do caminho CI).
for sym in CONFIG_THERMAL_DEFAULT_GOV_STEP_WISE=y \
	"# CONFIG_THERMAL_DEFAULT_GOV_FAIR_SHARE is not set" \
	"# CONFIG_THERMAL_DEFAULT_GOV_USER_SPACE is not set" \
	"# CONFIG_THERMAL_DEFAULT_GOV_POWER_ALLOCATOR is not set" \
	"# CONFIG_THERMAL_DEFAULT_GOV_BANG_BANG is not set"; do
	grep -qxF "$sym" "$DEFCONFIG" || { echo "FAIL defconfig: pin thermal ausente: $sym" >&2; exit 1; }
done
# Lane1926: IIO_BUFFER/KFIFO eram orfaos so do fragmento sensorhub
# (ausentes defconfig/seed, flip passava no checker). Cobrar os 3
# espelhos off; pin removido/flipado em qualquer um = FAIL.
for cfg in rodin_defconfig seed-off.config rodin-73-scp-sensorhub.config; do
	for sym in IIO IIO_BUFFER IIO_KFIFO_BUF; do
		grep -qxF "# CONFIG_$sym is not set" \
			"$ROOT/arch/arm64/configs/$cfg" || {
			echo "FAIL espelho IIO: $cfg sem pin off $sym" >&2
			exit 1; }
	done
done

test -s "$DEFCONFIG"
test -s "$DTS"
grep -q "NAO-FLASHABLE" "$DEFCONFIG"
grep -q "NAO-FLASHABLE" "$DTS"
# Firmware fail-closed (lane1801): sem consumidor request_firmware
# provado (SCP/connsys/GPU disabled), fallback userspace/capsule/
# coreboot ligados seriam superficie de carga/escrita sem dono.
for sym in CONFIG_FW_LOADER_USER_HELPER CONFIG_EFI_CAPSULE_LOADER CONFIG_GOOGLE_FIRMWARE CONFIG_GOOGLE_CBMEM CONFIG_GOOGLE_COREBOOT_TABLE; do
	grep -qxF "# $sym is not set" "$DEFCONFIG" || { echo "FAIL firmware: $sym nao esta explicitamente off" >&2; exit 1; }
done
# Lane1815: checker perigoso existia mas ninguem chamava no mini-build
# (so teste fora do CI) e nao cobria DEBUG_FS/CORESIGHT/KALLSYMS_ALL,
# ligados na main. Seed explicito antes de fetch/build: regressao
# =y/=m ou pin removido derruba aqui, nao depois do Image.
# Sem --fragments: divergencia pre-existente power-fonte-unica x seed
# (4 simbolos) ja reprova esse modo na main; nao mascarar nem alargar.
python3 "$ROOT/scripts/check_defconfig_perigoso.py" --seed "$DEFCONFIG"
# Audio AFE: 6 nos disabled, zero dai-link/DL0/FS19xx/IPIC/playback.
python3 "$ROOT/scripts/check-rodin-audio-afe-disabled.py" --root "$ROOT"
# Audio compile-only: afe/codec/amp wirados no overlay/OBJECTS/
# checkpatch com SOUND off; flip/remocao = FAIL antes do fetch.
python3 "$ROOT/scripts/check-rodin-audio-compile-only.py" --root "$ROOT"
# Wiring lote B: checkers novos nao podem ser orfaos (teste via
# glob/explicitos nao gateia o mini-build). CLI conferida na
# fonte: usb/camera/bateria/gps positional, resto --root.
python3 "$ROOT/scripts/check-rodin-audio-machine-gate.py" --root "$ROOT"
python3 "$ROOT/scripts/check-rodin-usb-mtu3-gate.py" "$ROOT"
python3 "$ROOT/scripts/check-rodin-sensorhub-gate.py" --root "$ROOT"
python3 "$ROOT/scripts/check-rodin-camera-seq-gate.py" "$ROOT"
python3 "$ROOT/scripts/check-rodin-bateria-et7480.py" "$ROOT"
python3 "$ROOT/scripts/check-rodin-lvts-arm-gate.py" --root "$ROOT"
python3 "$ROOT/scripts/check-rodin-gps-gate.py" "$ROOT"
# USB MTU3/xsphy disabled + PHY/Type-C estrangeiro off (lane1881).
# IOMMU/SMMU estrangeiro + core residual fora:
# pins off x3 espelhos, censo fechado, wiring anti-orfao.
# Connsys wifi/bt: guarda existia mas nunca rodava no CI (lane1761);
# flip de config/provider-wiring passava sem o checker. Fail-closed.
python3 "$ROOT/scripts/check-rodin-connsys-disabled.py" "$ROOT"
# Wifi-bt: primario/guard/objeto/pins (lane19); checker era orfao
# do mini-build, so o connsys rodava. Fail-closed, HW=0.
python3 "$ROOT/scripts/check-rodin-wifi-bt.py" "$ROOT"
# Gate contrato modem-ccci/wifi-bt: flip/credito sem prova
# D8+HW verificavel reprova (CCCI/CCIF sem HW fail-closed).
python3 "$ROOT/scripts/check-rodin-modem-wifi-credit-gate.py" "$ROOT"
# USB disabled + serial/ACM estrangeiros off (checker orfao nao gateia).
# Watchdog estrangeiro/RTC/suspend: checker era orfao (mini-build e CI
# nao chamavam; teste nao casava test_73_real_*). Fail-closed, HW=0.
# NVMEM/efuse estrangeiro: familia inteira off (HW=0, sem provider
# rodin provado); os dois checkers rodam aqui, nao so existem.
python3 "$ROOT/scripts/check-rodin-defconfig-power.py" "$DEFCONFIG"
# Camera/media/vcodec-ext: checker existia mas nunca era chamado.
# USB: MTU3 only, dual-role estrangeiro off, nos disabled.
# Camera/ISP: seninf/camisp disabled, nenhum ISP/sensor
# estrangeiro descrito, media/V4L2/ISP off (fail-closed).
# USB/extcon: checker nao-orfao (lane1896); pins EXTCON_* off, DTS disabled.

# Latentes: 27 fontes / 25 simbolos fora do overlay (cp/OBJECTS/inject
# so clk/pinctrl; gps-connsys saiu da lista na lane03: compile-only
# com cp/inject/OBJECTS/negativo, fontes nomeadas no checkpatch). Sem esta guarda a fonte apodrece/apaga, o fragmento
# ganha default y/m ou o defconfig liga o simbolo e o CI fica verde
# sem compilar nada (fail-open por omissao). clk-mt6899-mmsys NAO e
# latente: ja esta em cp/OBJECTS/System.map/.ko/checkpatch acima.
# Formato: SIMBOLO|Kconfig.frag|Makefile.frag|fonte.c[,fonte.h...]
LATENT=(
	"DRM_MEDIATEK_DSI_MT6899|drivers/gpu/drm/mediatek/Kconfig.mt6899-dsi|drivers/gpu/drm/mediatek/Makefile.mt6899-dsi|drivers/gpu/drm/mediatek/mtk_dsi_mt6899.c,drivers/gpu/drm/mediatek/mtk_dsi_mt6899.h"
	"TOUCHSCREEN_FOCALTECH_FT3683G|drivers/input/touchscreen/Kconfig.ft3683g|drivers/input/touchscreen/Makefile.ft3683g|drivers/input/touchscreen/focaltech-ft3683g.c,drivers/input/touchscreen/focaltech-ft3683g.h,drivers/input/touchscreen/rodin-touch-dual.h"
	"LEDS_AW21024|drivers/leds/Kconfig.aw21024|drivers/leds/Makefile.aw21024|drivers/leds/leds-aw21024.c"
	"PHY_MTK_MIPI_DPHY_MT6899|drivers/phy/mediatek/Kconfig.mt6899-mipi-dphy|drivers/phy/mediatek/Makefile.mt6899-mipi-dphy|drivers/phy/mediatek/phy-mtk-mipi-dphy-mt6899.c,drivers/phy/mediatek/phy-mtk-mipi-dphy-mt6899.h,drivers/phy/mediatek/phy-mtk-mipi-tx-pll-mt6899.c,drivers/phy/mediatek/phy-mtk-mipi-tx-pll-mt6899.h"
	"MTK_SCP_MT6899|drivers/remoteproc/Kconfig.mt6899-scp|drivers/remoteproc/Makefile.mt6899-scp|drivers/remoteproc/mtk_scp_mt6899.c,drivers/remoteproc/mtk_scp_mt6899.h"
	"NFC_MT6899_RODIN|drivers/nfc/Kconfig.mt6899-nfc|drivers/nfc/Makefile.mt6899-nfc|drivers/nfc/nfc-mt6899-rodin.c,drivers/nfc/nfc-mt6899-rodin-gate.h"
	"MTK_MT6899_LVTS_THERMAL|drivers/thermal/Kconfig.mt6899-lvts|drivers/thermal/Makefile.mt6899-lvts|drivers/thermal/mt6899-lvts.c,drivers/thermal/mt6899-lvts.h,drivers/thermal/mt6899-lvts-arm.h"
	"MTK_MT6899_IOMMU_SMI|drivers/iommu/Kconfig.mt6899-iommu-smi|drivers/iommu/Makefile.mt6899-iommu-smi|drivers/iommu/mtk-iommu-smi-mt6899.c,drivers/iommu/mtk-iommu-smi-mt6899.h"
	"DRM_MEDIATEK_DISP_DSC_MT6899|drivers/gpu/drm/mediatek/Kconfig.mt6899-disp-dsc|drivers/gpu/drm/mediatek/Makefile.mt6899-disp-dsc|drivers/gpu/drm/mediatek/mtk_disp_dsc_mt6899.c,drivers/gpu/drm/mediatek/mtk_disp_dsc_mt6899.h"
	"RODIN_MT6899_GPU|drivers/gpu/rodin-mt6899-gpu/Kconfig|drivers/gpu/rodin-mt6899-gpu/Makefile|drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.c,drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.h"
	"RODIN_MT6899_SENSORS|drivers/iio/sensors/Kconfig.fragment|drivers/iio/sensors/Makefile.fragment|drivers/iio/sensors/rodin-mt6899-sensors.c"
	"INPUT_RODIN_FINGERPRINT|drivers/input/Kconfig.rodin-fingerprint|drivers/input/Makefile.rodin-fingerprint|drivers/input/rodin-fingerprint.c,drivers/input/rodin-fingerprint-gate.h"
	"TOUCHSCREEN_GOODIX_GT9916R|drivers/input/touchscreen/Kconfig.gt9916r|drivers/input/touchscreen/Makefile.gt9916r|drivers/input/touchscreen/goodix-gt9916r.c,drivers/input/touchscreen/goodix-gt9916r.h"
	"VIDEO_MT6899_RODIN_CAMERA|drivers/media/platform/mediatek/mt6899-rodin-camera/Kconfig|drivers/media/platform/mediatek/mt6899-rodin-camera/Makefile|drivers/media/platform/mediatek/mt6899-rodin-camera/rodin_camera.c,drivers/media/platform/mediatek/mt6899-rodin-camera/rodin_camera_policy.h,drivers/media/platform/mediatek/mt6899-rodin-camera/rodin_camera_seq_gate.h"
	"MTK_CCCI_MT6899|drivers/misc/mediatek/ccci/Kconfig.mt6899-ccci|drivers/misc/mediatek/ccci/Makefile.mt6899-ccci|drivers/misc/mediatek/ccci/mtk-ccci-mt6899.c,drivers/misc/mediatek/ccci/mtk-ccci-mt6899.h"
	"MTK_WIFI_BT_MT6899|drivers/net/wireless/mediatek/mt6899-wifi-bt/Kconfig|drivers/net/wireless/mediatek/mt6899-wifi-bt/Makefile|drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.c,drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.h"
	"CHARGER_MT6363_RODIN|drivers/power/supply/Kconfig.mt6363-charger-rodin|drivers/power/supply/Makefile.mt6363-charger-rodin|drivers/power/supply/mt6363-charger-rodin.c,drivers/power/supply/mt6363-charger-gate.h"
	"SCSI_UFS_MT6899_GATE|drivers/ufs/host/Kconfig.ufs-mt6899|drivers/ufs/host/Makefile.ufs-mt6899|drivers/ufs/host/ufs-mt6899.c,drivers/ufs/host/ufs-mt6899-gate.h"
	"RODIN_MT6899_USB|drivers/usb/host/Kconfig|drivers/usb/host/Makefile|drivers/usb/host/rodin-mt6899-usb.c,include/rodin/usb_mtu3_gate.h"
	"WDT_MT6899_RODIN|drivers/watchdog/Kconfig.mt6899-wdt|drivers/watchdog/Makefile.mt6899-wdt|drivers/watchdog/mtk-wdt-mt6899-rodin.c,drivers/watchdog/mtk-wdt-mt6899-rodin-gate.h"
	"RODIN_MT6899_SENSORHUB|drivers/iio/sensors/Kconfig.sensorhub|drivers/iio/sensors/Makefile.sensorhub|drivers/iio/sensors/rodin-sensorhub.c,drivers/iio/sensors/rodin-sensorhub-gate.h"
	"BATTERY_RODIN_DIAG|drivers/power/supply/Kconfig.rodin-battery-diag|drivers/power/supply/Makefile.rodin-battery-diag|drivers/power/supply/rodin-battery-diag.c,drivers/power/supply/rodin-battery-gate.h"
	"RODIN_GPS_GATE|drivers/gnss/Kconfig.rodin-gps-gate|drivers/gnss/Makefile.rodin-gps-gate|drivers/gnss/rodin-gps-gate.c,drivers/gnss/rodin-gps-driver.c,drivers/gnss/rodin-gps-gate.h"
	"RODIN_CONNSYS_WIFI_BT|drivers/net/wireless/mediatek/rodin/Kconfig|drivers/net/wireless/mediatek/rodin/Makefile|drivers/net/wireless/mediatek/rodin/rodin_connsys_wifi_bt.c"
	"RODIN_GNSS|drivers/gnss/Kconfig.rodin-gnss|drivers/gnss/Makefile.rodin-gnss|drivers/gnss/rodin_gnss.c"
)
latent_c=()
latent_all=() # .c+.h: header latente tambem passa no checkpatch
for entry in "${LATENT[@]}"; do
	IFS='|' read -r sym kcfg mkfrag srcs <<<"$entry"
	for f in "$kcfg" "$mkfrag"; do
		test -s "$ROOT/$f" || { echo "FAIL latente: fragmento ausente/vazio: $f" >&2; exit 1; }
	done
	# simbolo definido exatamente 1x e sem default que ligue sozinho
	ndef="$(awk -v s="config $sym" '$0 == s { c++ } END { print c + 0 }' "$ROOT/$kcfg")"
	if [ "$ndef" -ne 1 ]; then
		echo "FAIL latente: config $sym definido $ndef vezes em $kcfg" >&2; exit 1
	fi
	if grep -qE '^[[:space:]]*default[[:space:]]+(y|m)([[:space:]]|$)' "$ROOT/$kcfg"; then
		echo "FAIL latente: $sym com default y/m em $kcfg (sem prova/HW)" >&2; exit 1
	fi
	if grep -qxE "CONFIG_$sym=y" "$DEFCONFIG" || { grep -qxE "CONFIG_$sym=m" "$DEFCONFIG" && [ "$sym" != TOUCHSCREEN_FOCALTECH_FT3683G ] && [ "$sym" != LEDS_AW21024 ]; }; then
		echo "FAIL latente: CONFIG_$sym ligado no defconfig (sem prova/HW)" >&2; exit 1
	fi
	# obj- do fragmento: todo objeto tem fonte e toda fonte .c tem
	# objeto (pll ja foi orfao sem linha no Makefile uma vez)
	objs="$(sed -n "s|^obj-\$(CONFIG_$sym)[[:space:]]*+=[[:space:]]*||p" "$ROOT/$mkfrag" | tr '\n' ' ')"
	if [ -z "$objs" ]; then
		echo "FAIL latente: $mkfrag sem obj-\$(CONFIG_$sym)" >&2; exit 1
	fi
	# Objeto composto (camera): obj- aponta p/ .o sem .c proprio;
	# as partes vem de "<obj>-y :=". Sem resolver, a guarda reprova
	# fonte legitima e o inject descartava a parte em silencio.
	for obj in $objs; do
		parts="$(sed -nE "s#^${obj%.o}-(y|objs)[[:space:]]*:=?[[:space:]]*##p" "$ROOT/$mkfrag")"
		if [ -n "$parts" ]; then
			objs="${objs//$obj/$parts}"
		fi
	done
	nobj=0
	for obj in $objs; do
		# obj pode ter prefixo de subdir (sensors/... injetado em
	# drivers/iio/Makefile): fonte casa pelo basename no dir
	# do fragmento, nunca pelo caminho cru.
	test -s "$ROOT/$(dirname "$mkfrag")/$(basename "${obj%.o}").c" || { echo "FAIL latente: $obj sem fonte em $(dirname "$mkfrag")" >&2; exit 1; }
		nobj=$((nobj + 1))
	done
	nc=0
	IFS=',' read -ra src_list <<<"$srcs"
	for f in "${src_list[@]}"; do
		test -s "$ROOT/$f" || { echo "FAIL latente: fonte ausente/vazia: $f" >&2; exit 1; }
		latent_all+=("$ROOT/$f")
		case "$f" in
		*.c)
			nc=$((nc + 1))
			latent_c+=("$ROOT/$f")
			case " $objs " in
			*" $(basename "${f%.c}").o "*|*"/$(basename "${f%.c}").o "*) ;;
			*) echo "FAIL latente: $f orfao, sem obj- em $mkfrag" >&2; exit 1 ;;
			esac
			;;
		esac
	done
	if [ "$nobj" -ne "$nc" ]; then
		echo "FAIL latente: $sym tem $nobj objetos p/ $nc fontes .c" >&2; exit 1
	fi
done
# Contadores medidos na arvore pos-loteB (lane19, nunca soma de
# delta declarado: colisoes ja provadas coord4 V5/V6).
latent_esperado_c=27 # lane9: +rodin_connsys_wifi_bt.c +rodin_gnss.c
latent_esperado_all=52 # lane9: idem, sem header novo
if [ "${#latent_c[@]}" -ne "$latent_esperado_c" ]; then
	echo "FAIL latente: esperado $latent_esperado_c fontes .c, veio ${#latent_c[@]}" >&2; exit 1
fi
if [ "${#latent_all[@]}" -ne "$latent_esperado_all" ]; then
	echo "FAIL latente: esperado $latent_esperado_all fontes .c+.h, veio ${#latent_all[@]}" >&2; exit 1
fi
echo "latentes OK: ${#LATENT[@]} simbolos desligados, ${#latent_c[@]} fontes .c (${#latent_all[@]} .c+.h) com fragmento/obj-"
# Fingerprint Goodix SPI2+TEE fail-closed tambem no job que compila
# a Image (antes so o job mini/DTB rodava): xiaomi/goodix/spi2
# disabled, zero enroll/TEE, CONFIG_TEE/OPTEE desarmados.
python3 "$ROOT/scripts/check_fingerprint_disabled.py" "$DTS"
# RTC MT6685/wakeup/alarm: checker existia mas ninguem chamava (CI so
# roda test_73_real_*; wakeup-source no &mt6685_rtc passava verde).
# Fail-closed aqui, antes do fetch: cadeia spmi/mfd/rtc disabled,
# zero wakeup-source/wakealarm, RTC/SPMI/MFD_MT6685 off. HW=0.
python3 "$ROOT/scripts/check-rodin-watchdog-rtc-suspend.py" --root "$ROOT"
# Suspend binding+build: no disabled casado com binding proprio e
# objeto compile-only abaixo; checker orfao nao gateia (HW=0).
python3 "$ROOT/scripts/check-rodin-suspend-driver.py" --root "$ROOT"
# USB MTU3+mtk-xhci+xsphy/tphy disabled, DWC3/DWC2 off (lane1756:
# checker existia mas ninguem chamava -- flip/mirror passava no CI).
python3 "$ROOT/scripts/check-rodin-usb-disabled.py"
# Modem/CCIF + connsys: guardas existiam mas nao rodavam no CI (so o
# audio rodava) e os testes nao casam test_73_real_*. Sem isto, flip
# de no/simbolo ou remocao do fragmento passava verde (o DTB so conta
# status okay==1). Fail-closed antes de fetch/build, HW=0.
test -s "$ROOT/scripts/check-rodin-modem-ccci-disabled.py"
python3 "$ROOT/scripts/check-rodin-modem-ccci-disabled.py" "$ROOT"
# Esqueleto CCCI (noite-0621/04): checker existia orfao; sem esta
# linha probe -ENODEV/nos disabled/pin do fragmento skeleton
# apodreciam com CI verde. Simbolo so no fragmento skeleton,
# fora do defconfig (sem flip), HW=0.
test -s "$ROOT/scripts/check-rodin-modem-ccci-skeleton.py"
python3 "$ROOT/scripts/check-rodin-modem-ccci-skeleton.py" "$ROOT"
# Camera: 9 nos seninf/camisp/cam-raw disabled, zero imgsensor e
# media/camsys off no defconfig e em todo fragmento. Sem esta linha
# o checker existia mas o CI nunca o rodava: ligar MEDIA_SUPPORT=y
# ou descrever sensor disabled passava (okay-count=1 nao pega).
# CLI posicional [repo-root], sem --root (diferente do audio).
# Lane18: objeto compile-only abaixo nao liga nada; o pin not-set
# tem que existir no defconfig (anti-flip/anti-CONFIG explicito).
grep -qxF "# CONFIG_VIDEO_MT6899_RODIN_CAMERA is not set" "$DEFCONFIG" || { echo "FAIL defconfig: VIDEO_MT6899_RODIN_CAMERA tem que ficar OFF (camera compile-only, NAO-FLASHABLE)" >&2; exit 1; }
python3 "$ROOT/scripts/check-rodin-camera-disabled.py" "$ROOT"
# IOMMU/SMI: 42 nos disabled x2 (fragmento+placa), zero iommus/
# mediatek,larb, MTK_IOMMU off (sem driver data mt6899 no 7.3).
python3 "$ROOT/scripts/check-rodin-iommu-smi-disabled.py" --root "$ROOT"
# IOMMU binding+DT (lane F6): 3 bindings fecham os 7 compatibles
# dos 42 nos; sem isto nao havia binding nenhum p/ dt-schema e um
# fallback/vendor prop entrava silencioso. Fail-closed, HW=0.
test -s "$ROOT/scripts/check-rodin-iommu-binding.py"
python3 "$ROOT/scripts/check-rodin-iommu-binding.py" --root "$ROOT"
# IOMMU/SMI skeleton driver/build: probe -ENODEV, simbolo OFF x3,
# objeto compile-only wirado; sem isto o esqueleto apodrece ou
# vira driver real sem o CI ver. Fail-closed, HW=0.
python3 "$ROOT/scripts/check-rodin-iommu-smi-driver.py" --root "$ROOT"
# Clocks infra/topckgen/apmixed/pericfg: pais/fatores/ids exatos,
# 4 nos disabled, voter so no apmixedsys. Checker existia orfao:
# workflow so faz sintaxe de scripts/*.py e roda test_73_real_*.
python3 "$ROOT/scripts/check-rodin-clk-parents.py" "$ROOT"
python3 "$ROOT/scripts/check-mt6899-clk-spi-hwv.py" "$ROOT"
python3 "$ROOT/scripts/check-mt6899-pin-fields.py" "$ROOT"
# Providers clocks (lane3 reposicao-2155): checker existia orfao e
# reprovava a main (voter topckgen+apmixedsys=2, pinava 1); censo
# dos 6 dominios sem provider real (infra/pericfg sem driver, vlp
# ausente, mmsys0/1+ovlsys skeleton defer). Fail-closed, HW=0.
test -s "$ROOT/scripts/check-rodin-clocks-provider.py"
python3 "$ROOT/scripts/check-rodin-clocks-provider.py" "$ROOT"
test -s "$ROOT/scripts/check-rodin-clocks-missing-domains.py"
python3 "$ROOT/scripts/check-rodin-clocks-missing-domains.py" --root "$ROOT"
# GICv3/EINT: tabela DTS=header, nos disabled, validator nao-orfao.
python3 "$ROOT/scripts/check-rodin-gic-eint.py" --root "$ROOT"
# Watchdog/RTC/suspend/timer/GPT disabled: checker existia sem
# nenhum chamador no CI (furo lane1779); barato, antes do fetch.
# MMC/SD: mmc1(SD)/mmc2(SDIO) disabled sem provider parcial e
# MMC_MTK=y com objeto provado abaixo (antes: =y sem mtk-sd.o).
python3 "$ROOT/scripts/check-rodin-mmc-sd-disabled.py" --root "$ROOT"
for sym in CONFIG_MMC=y CONFIG_MMC_BLOCK=y CONFIG_MMC_MTK=y; do
	grep -qxF "$sym" "$DEFCONFIG" || { echo "FAIL defconfig: $sym ausente (nao =m)" >&2; exit 1; }
# Regulators MT6363/MT6368/MT6375 (lane1781): os checkers existiam e
# passavam, mas nenhum era chamado aqui nem no workflow -- always-on,
# supply ligado a provider disabled ou REGULATOR_*/MFD_* =y no
# defconfig passavam no CI (a contagem de status okay do DTB so pega
# flip de status). Fail-closed: checker ausente/quebrado derruba.
done
for checker in check-rodin-mt6363-disabled.py \
	check-rodin-mt6363-consumers.py \
	check-rodin-mt6363-rail-consumers.py \
	check-rodin-mt6368-rail-consumers.py \
	check-rodin-power-failclosed.py \
	check-rodin-defconfig-power.py \
	check-rodin-dts-orphans.py; do
	test -s "$ROOT/scripts/$checker" || { echo "FAIL checker ausente: $checker" >&2; exit 1; }
	python3 "$ROOT/scripts/$checker"
done
# SPMI topology (noite-2142/04): janelas reg/reg-names do barramento,
# USIDs 4/5/9 unicos, CONFIG_SPMI* off em todo fragmento e status
# pinado no binding MT6363 -- nenhum checker anterior cobria isso.
test -s "$ROOT/scripts/check-rodin-spmi-topology.py" || { echo "FAIL checker ausente: check-rodin-spmi-topology.py" >&2; exit 1; }
python3 "$ROOT/scripts/check-rodin-spmi-topology.py" --root "$ROOT"
# MT6363 SPMI/regulator driver skeleton (noite-2242/04): tabela de
# rails do header == DTS, probe -ENODEV, zero API de atuacao.
test -s "$ROOT/scripts/check-rodin-mt6363-spmi-regulator-driver.py" || { echo "FAIL checker ausente: check-rodin-mt6363-spmi-regulator-driver.py" >&2; exit 1; }
python3 "$ROOT/scripts/check-rodin-mt6363-spmi-regulator-driver.py" --root "$ROOT"
# Sensores/termica/charger compile-only (lane10 noite-0621): objeto
# fora de OBJECTS/overlay/injecao ou pin flipado = FAIL pre-fetch.
test -s "$ROOT/scripts/check-rodin-sens-term-chg-build.py" || { echo "FAIL checker ausente: check-rodin-sens-term-chg-build.py" >&2; exit 1; }
python3 "$ROOT/scripts/check-rodin-sens-term-chg-build.py" --root "$ROOT"
# Vcodec/VPU: sem no DTS, VDE/VEN ausentes, config off pinado.
python3 "$ROOT/scripts/check-rodin-vcodec-disabled.py" --root "$ROOT"
# CMDQ/GCE: nos disabled sem clocks/consumidor, MTK_CMDQ off pinado.
python3 "$ROOT/scripts/check-rodin-cmdq-gce-disabled.py" --root "$ROOT"
# GPS/GNSS: consys disabled, combo+GNSS off no defconfig/fragmento.
python3 "$ROOT/scripts/check-rodin-gps-connsys.py" "$ROOT"
# DMA/APDMA/CQDMA: apdma disabled, 0 dmas/cqdma, pins OFF (lane1786).
python3 "$ROOT/scripts/check-rodin-dma-disabled.py" --root "$ROOT"
# Crypto/HWRNG: sem no MT6899 no DTS, driver de outro SoC/TEE/AF_ALG off.
python3 "$ROOT/scripts/check-rodin-crypto-hwrng-disabled.py" --root "$ROOT"
# Power/devfreq fail-closed (lane1795): checker existia mas o CI nao
# o rodava; governors devfreq =y sem provider DDR/EMI passavam.
python3 "$ROOT/scripts/check-rodin-defconfig-power.py"
# I2C/SPI: barramentos auditados disabled, override sem identidade,
# nenhum barramento nao auditado (lane1802).  Sem isto o checker
# existia mas o CI nunca o rodava.
python3 "$ROOT/scripts/check_rodin_i2c_spi_disabled.py" --root "$ROOT"
# Memoria: zram RAM-only, sem writeback/zswap/CMA (lane1803).
python3 "$ROOT/scripts/check-rodin-memory-failclosed.py" --root "$ROOT"
# Pinctrl binding==DT==driver (F5): reg/nomes const, 235 pins,
# disabled, sem mediatek,eint/pinctrl-0; mutacao em qualquer lado FAIL.
python3 "$ROOT/scripts/check-rodin-pinctrl-binding-dt.py" --root "$ROOT"
# IOCFG x EINT sparse (noite-2242 lane02): checker+teste existiam
# mas o CI nunca rodava; particao 131/104/21, func vendor verbatim,
# sem wiring mediatek,eint/gpio-controller, tudo disabled.
python3 "$ROOT/scripts/check-rodin-iocfg-eint-sparse.py" --root "$ROOT"
# Defconfig fonte-unica/regen estrutural (noite-2242 lane07): seed-off
# e fragmentos nao podem divergir do defconfig (mutante so-no-seed
# passava); REGEN real segue BLOCKED declarado, nunca PASS falso.
python3 "$ROOT/scripts/check-rodin-defconfig-regen.py" --root "$ROOT"
python3 "$ROOT/scripts/check-rodin-defconfig-regen.py" --root "$ROOT" --self-test
# Regen fonte-unica gerador (noite-0112 lane04): seed-off.config e
# GERADO do rodin_defconfig; fragmento so-no-fragmento/divergente ou
# seed editado a mao = drift FAIL. --write regrava (idempotente).
python3 "$ROOT/scripts/regen-rodin-defconfig.py" --root "$ROOT"
python3 "$ROOT/scripts/regen-rodin-defconfig.py" --root "$ROOT" --self-test
# Series+SHA256 manifestos (noite-2242 lane08): numeracao 0001..N,
# disco==series e hash real == SHA256SUMS/manifesto/renumeracao.
python3 "$ROOT/scripts/check-series-sha256-manifesto.py" "$ROOT"
python3 "$ROOT/scripts/test-check-series-sha256-manifesto.py"
# Touch dual-source exclusivity (noite-2242 lane10): varre todo
# dts/mediatek + todo configs/*.config; checker/teste eram orfaos.
python3 "$ROOT/scripts/check_touch_dual_source.py" --root "$ROOT"
python3 "$ROOT/scripts/test_touch_dual_source.py"
# Bindings ondas34 A/C/D/E/F-USB (fail-closed): schemas novos no
# path canonico + expected fase A; checker nomeado por lane, sem
# isto schema vira papel orfao. UFS fora (binding+checker ja na
# main). Testes entram pelo glob test_73_real_* (run-lane-tests).
for checker in check-rodin-clocks-binding.py \
	check-rodin-cbnd-bindings.py check-rodin-d-bindings.py \
	check-rodin-e-binding-residual.py \
	check-rodin-usb-bindings.py; do
	test -s "$ROOT/scripts/$checker" || { echo "FAIL checker ausente: $checker" >&2; exit 1; }
done
python3 "$ROOT/scripts/check-rodin-clocks-binding.py" --root "$ROOT"
python3 "$ROOT/scripts/check-rodin-cbnd-bindings.py" "$ROOT"
python3 "$ROOT/scripts/check-rodin-d-bindings.py" "$ROOT"
python3 "$ROOT/scripts/check-rodin-e-binding-residual.py" "$ROOT"
python3 "$ROOT/scripts/check-rodin-usb-bindings.py" "$ROOT"
# PWM/backlight: zero provedor/consumidor sem no DTS (lane1804).
python3 "$ROOT/scripts/check-rodin-pwm-disabled.py" --root "$ROOT"
# USB/HID (lane1810): checker existia mas ninguem invocava no CI
# (nem o teste dele entrava no glob do workflow) -- espelho
# fragmento<->defconfig, DWC3/DWC2 off, nos disabled e cadeia
# HID/input-USB =y nunca eram provados. Fail-closed como o audio.
# Media rc/cec: RC/LIRC/CEC OFF explicito (sem IR/HDMI no rodin);
# select ligando CEC_CORE/RC_CORE tem que derrubar aqui e no
# loop de simbolos do defconfig abaixo, nunca passar silencioso.
python3 "$ROOT/scripts/check-rodin-media-rc-cec-disabled.py" --root "$ROOT"
# Extcon fail-closed: sem no DTS, provider religado/sem pin = FAIL
# pre-build; a sobrevivencia do .config derruba select que religue.
for sym in EXTCON_PTN5150 EXTCON_USB_GPIO EXTCON_USBC_CROS_EC; do
	grep -qxF "# CONFIG_${sym} is not set" "$DEFCONFIG" || { echo "FAIL defconfig: $sym sem pin off (extcon sem no/provider)" >&2; exit 1; }
done
# IOMMU estrangeiro (ARM SMMU & cia) fora: pins off
# nos 2 configs + zero compatible estrangeiro no DTS.
python3 "$ROOT/scripts/check-rodin-iommu-estrangeiro.py" --root "$ROOT"
# CAN/RFKILL/wireless: sem no CAN no DTS e connsys disabled;
# qualquer flip = FAIL antes do fetch/build (lane1824).
python3 "$ROOT/scripts/check-rodin-can-wireless-disabled.py" --root "$ROOT"
# MTD/NAND: pin off apagado nao passa; familia proibida em
# qualquer config e compatible nos mt6899*.dts[i] (UFS disabled).
python3 "$ROOT/scripts/check-rodin-mtd-nand-disabled.py" --root "$ROOT"
# GPIO/pinctrl estrangeiro off explicito (lane1829), antes do fetch.
python3 "$ROOT/scripts/check-rodin-gpio-ext-disabled.py" --root "$ROOT"
# Power-supply estrangeiro fail-closed: checker existia mas nunca
# era chamado (CI so roda test_73_real_*); BATTERY_*/POWER_SUPPLY_*
# fora do par BQ27XXX/MT6375=m reprova antes de fetch/build.
python3 "$ROOT/scripts/check-rodin-defconfig-power.py" \
    "$DEFCONFIG" --fragments "$ROOT/arch/arm64/configs"
# SCPSYS/HFRPSYS pmdomain: mt6899-scpsys.dtsi nao e incluido no DTS
# compilado (okay==1 nao o ve) e o checker era orfao (teste fora do
# glob test_73_real_* do CI): sem esta chamada, flip p/ okay/sem
# status, ENABLE_ALLOWED=1 ou consumidor sem status passava verde.
python3 "$ROOT/scripts/check-rodin-scpsys-hfrp-domains.py" --root "$ROOT"
# Mailbox/remoteproc estrangeiro (MHU/ADSP): fonte-unica reprova
# provider ligado ou pin MAILBOX apagado/comentado (HW=0).
python3 "$ROOT/scripts/check-rodin-power-fonte-unica.py" --effective
# SCP mailbox/rpmsg fail-closed (noite-0650 lane08): rpmsg okay
# sem mboxes/memory-region, provider ou firmware = FAIL (HW=0).
python3 "$ROOT/scripts/check-rodin-scp-rpmsg.py" "$ROOT"
# Allowlist mailbox/rpmsg: denylist deixava reg/IPI/required furar.
python3 "$ROOT/scripts/check-rodin-scp-mailbox-allowlist.py" "$ROOT"
# Display/touch + fbdev legado off (checker era orfao: CI nao chamava).
python3 "$ROOT/scripts/check_defconfig_display_touch.py" --root "$ROOT"
# VT/VT_CONSOLE=y + DRM_VKMS=m, FB/fbcon segue off (HW=0).
python3 "$ROOT/scripts/check-rodin-vt-vkms.py" --root "$ROOT"
# Input keyboard/mouse/joystick estrangeiro off (L1835, HW=0).
python3 "$ROOT/scripts/check-rodin-input-ext-disabled.py" --root "$ROOT"
# Vibrator/haptics: AW86927/PWM off pinados, ausencia de no sem provider (HW=0).
python3 "$ROOT/scripts/check-rodin-haptics-vibrator.py" --root "$ROOT"
# Keypad/kpd matriz off + serial UART AP exato (reposicao-1742 05/06, HW=0).
test -s "$ROOT/scripts/check-rodin-keypad-kpd.py"
python3 "$ROOT/scripts/check-rodin-keypad-kpd.py"
test -s "$ROOT/scripts/check-rodin-serial-uart-ap.py"
python3 "$ROOT/scripts/check-rodin-serial-uart-ap.py" --root "$ROOT"
# Ethernet/PHY estrangeiros off (default y invisivel nao volta).
python3 "$ROOT/scripts/check-rodin-ethernet-ext-disabled.py" --root "$ROOT"
# MFD estrangeiro: pins explicitos no defconfig + espelho nos
# fragmentos; checker orfao deixava apagar/flipar pin com CI verde.
python3 "$ROOT/scripts/check-rodin-defconfig-power.py" --fragments "$ROOT/arch/arm64/configs"
# RPMSG estrangeiro QCOM/CROS: fonte-unica reprova transporte
# ligado ou pin apagado/comentado (HW=0).
# Clk estrangeiro: CS2000/PWM/RS9/VC3/VC5/XLNX off pinado, MT6899=y.
python3 "$ROOT/scripts/check-rodin-clk-estrangeiro.py" --root "$ROOT"
# Providers clk/pinctrl/iommu fail-closed (F7): censo fechado nos
# espelhos/fragmentos/allowlist; estrangeiro religado = FAIL.
python3 "$ROOT/scripts/check-rodin-providers-defconfig.py" --root "$ROOT"
# Censo total defconfig (caca3 lane6): 160 pins orfaos sem checker
# nomeando; flip/apagar nos espelhos = FAIL, pin novo sem censo = FAIL.
python3 "$ROOT/scripts/check-rodin-defconfig-censo-total.py" --root "$ROOT"
# DMA estrangeiro (FSL/MV/PL330/Xilinx/Qcom/DW) off, pin no defconfig+seed.
python3 "$ROOT/scripts/check-rodin-dma-ext-disabled.py" --root "$ROOT"
# TPM estrangeiro/HWRNG: 7 OFF pinados, zero no tpm/cr50/infineon.
python3 "$ROOT/scripts/check-rodin-tpm-hwrng-disabled.py" --root "$ROOT"
# Storage fail-closed: nos MMC/UFS disabled e host MMC estrangeiro
# banido, no defconfig e no espelho seed-off (lane1852).
for cfg in "$DEFCONFIG" "$ROOT/arch/arm64/configs/seed-off.config"; do
	python3 "$ROOT/scripts/check-rodin-storage-guard.py" --dts "$ROOT/arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi" "$DTS" --defconfig "$cfg"
done
# Storage fail-closed antes do fetch: guard reprova NVMe/M.2/MTD/BSG
# ligados e no storage fora de disabled (NAO-FLASHABLE, HW=0).
python3 "$ROOT/scripts/check-rodin-storage-guard.py" \
	--dts "$ROOT/arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi" \
	"$ROOT/arch/arm64/boot/dts/mediatek/mt6899-rodin.dts" \
	--defconfig "$DEFCONFIG"
# UFS MT6899 esqueleto (noite-0753 lane05): checker+mutantes eram
# orfaos (mini-build/run-lane-tests nao chamavam); flip de gate/
# probe/default/config ou status okay no DTS passava verde.
# Fail-closed antes do fetch, HW=0, zero escrita UFS.
test -s "$ROOT/scripts/check-rodin-ufs-mt6899-driver.py"
python3 "$ROOT/scripts/check-rodin-ufs-mt6899-driver.py" --root "$ROOT"
test -s "$ROOT/tests/test_rodin_ufs_mt6899_driver.py"
python3 "$ROOT/tests/test_rodin_ufs_mt6899_driver.py"
# UFS objeto+simbolo exato (lane28): OBJECTS tinha o .o mas o
# loop so fazia test -s/readelf; objeto sem simbolo ou de outro
# driver passava. Checker+mutantes antes do fetch, HW=0.
test -s "$ROOT/scripts/check-rodin-ufs-object-symbol.py"
python3 "$ROOT/scripts/check-rodin-ufs-object-symbol.py" --root "$ROOT"
test -s "$ROOT/tests/test_rodin_ufs_object_symbol.py"
python3 "$ROOT/tests/test_rodin_ufs_object_symbol.py"
# Fonte unica power: canonico+seed; devfreq estrangeiro fora do
# canonico e FAIL antes do fetch (checker existia, ninguem chamava).
# USB: nos MTU3/xhci/xsphy disabled + DWC2/3 e host estrangeiro
# (EHCI/OHCI/ISP1760/Renesas) off; checker orfao nao gateia nada.
# APU/NPU estrangeiro residual: nos disabled + accel/rpmsg estrangeiro off.
python3 "$ROOT/scripts/check-rodin-apu-iommu-power.py" "$ROOT"
# DRM bridge/panel estrangeiro (lane1865): zero no defconfig/seed.
# Painel real e O10 (DTS disabled, sem driver); bridge sem no no DTS.
for cfg in "$DEFCONFIG" "$ROOT/arch/arm64/configs/seed-off.config"; do
	test -s "$cfg" || { echo "FAIL drm-bridge-ext: ausente $cfg" >&2; exit 1; }
	if grep -qE '^CONFIG_DRM_(PANEL_|DISPLAY_CONNECTOR|SIMPLE_BRIDGE|I2C_|ITE_|LONTIUM_|PARADE_|SII902X|THINE_|TOSHIBA_|TI_|ANALOGIX_|CDNS_|NWL_)[A-Z0-9_]*=[ym]$' "$cfg"; then
		echo "FAIL drm-bridge-ext: bridge/panel estrangeiro ligado em $cfg" >&2; exit 1
	fi
done
# Display/touch + backlight estrangeiro off (fail-closed, lane1868).
# DVB/tuner estrangeiro OFF: pin core + nenhum DVB_/TUNER_ ligado.
python3 "$ROOT/scripts/check-rodin-dvb-tuner-disabled.py" --root "$ROOT"
# Display/touch + DRM estrangeiro off (lane1870): checker antes orfao.
# Camera: seninf/camisp/cam-raw disabled, nenhum sensor (nem
# estrangeiro ar/mt9/hi/hm/sr/vd) descrito, media/camsys off.
# Pinctrl/GPIO estrangeiro off nos 3 espelhos (lane1874, seed incluso).
python3 "$ROOT/scripts/check-rodin-pinctrl-gpio-espelhos.py" --root "$ROOT"
# Touch/display: pins estrangeiros off nos 3 espelhos + nos disabled
# (sem status = okay implicito). Antes do fetch, fail-closed.
python3 "$ROOT/scripts/check_display_touch_disabled.py"
# Display shapes (lane10 noite-2112): checkers existiam orfaos e o
# panel-o10 estava stale vs binding (port@0 literal); flip okay nos
# shapes nao passava por nenhum gate do CI. HW=0, sem flip.
python3 "$ROOT/scripts/check-rodin-display-ports.py" --root "$ROOT" --patches "$ROOT/patches/rodin"
python3 "$ROOT/scripts/check-rodin-panel-o10.py" --root "$ROOT" --patches "$ROOT/patches/rodin" --lane50-shape "$ROOT/arch/arm64/boot/dts/mediatek/mt6899-rodin-display-ports-shape.dts"
# Touch goodix-0129: storm probe + guard 0124/0125 (testes eram
# orfaos; fix glob 0126=pci quebrava). Mock offline, HW=0, DT disabled.
python3 -m unittest discover -s "$ROOT/tests" -p 'test_goodix_storm*.py'
# Interconnect/NoC estrangeiro: pins off exatos, sem ressurreicao.
python3 "$ROOT/scripts/check-rodin-interconnect-disabled.py" --root "$ROOT"
# Power fail-closed: checkers existiam orfaos (ninguem chamava);
# devfreq estrangeiro =y passava com 0 erros sem eles.
# Media/RC/CEC estrangeiro OFF (19 pins x3 espelhos, HW=0): o
# checker de camera e orfao e nao cobre RC/LIRC/IR/CEC.
python3 "$ROOT/scripts/check-rodin-media-ext-disabled.py" --root "$ROOT"
# Power defconfig fail-closed (lane1889): HARD_OFF explicito, modo padrao.
# WLAN estrangeiro: pins nos 3 espelhos, zero flip (consys e o caminho real).
python3 "$ROOT/scripts/check-rodin-wireless-ext-disabled.py" "$ROOT"
# NFC/eSE: NFCC nao identificado + eSE nunca alvo; censo
# estrangeiro pinado off (lane1891). Arg posicional = ROOT.
python3 "$ROOT/scripts/check-rodin-nfc-ese.py" "$ROOT"
# Esqueleto NFC latente: probe -ENODEV, sem poll/CE/firmware/SE.
python3 "$ROOT/scripts/check-rodin-nfc-driver.py" "$ROOT"
# NFC+fingerprint compile-only: objeto sem simbolo ligado
# nem Image/.ko; fingerprint nem latente era (lane08).
python3 "$ROOT/scripts/check-rodin-nfc-fp-objects.py" "$ROOT"
# Fingerprint/TEE fail-closed tambem no job Image (antes so o
# job mini/DTB rodava): nos disabled, zero enroll, TEE off.
# Hwmon estrangeiro residual fora: pins off x3 espelhos,
# censo fechado HWMON_*/SENSORS_*/fan, wiring anti-orfao.
python3 "$ROOT/scripts/check-rodin-hwmon-estrangeiro.py" --root "$ROOT"
# BT estrangeiro/residual + connsys: fail-closed antes do fetch.
python3 "$ROOT/scripts/check-rodin-bt-ext-disabled.py" --root "$ROOT"
# Security/keys (lane1913/1899): KEYS explicito (antes so via
# select do FS_ENCRYPTION); trusted/encrypted sem TPM/TEE,
# PF_KEY deprecated e xt_bpf legado off nos 3 espelhos.
python3 "$ROOT/scripts/check-rodin-security-keys-disabled.py" --root "$ROOT"
# TEE/GenZone (noite-0650 lane05): sem no/consumer gzvm, reserved
# sem overlap armado, MTK_GZVM off; tambem no job Image.
python3 "$ROOT/scripts/check-rodin-tee-genzone-disabled.py" --root "$ROOT"
# DMA/CMA: pin off exato CMA/DMA_CMA/DMABUF_HEAPS_CMA/ZONE_DMA (lane1920).
python3 "$ROOT/scripts/check-rodin-dma-cma-disabled.py" --root "$ROOT"

if [ ! -e "$TREE/.git" ]; then # dir ou arquivo (worktree)
	mkdir -p "$TREE"
	git -C "$TREE" init -q
	git -C "$TREE" remote add origin "$KERNEL_URL"
fi
head_pin="$(git -C "$TREE" rev-parse HEAD 2>/dev/null)" || head_pin=none
if [ "$head_pin" != "$PIN" ]; then
	git -C "$TREE" fetch -q --depth 1 origin "$PIN"
fi
# Arvore suja de run anterior (overlay/injecoes/tamper) NAO pode ser
# reusada so porque HEAD==PIN: reset tracked + remove untracked do
# scratch, depois o overlay e reaplicado do zero.
git -C "$TREE" checkout -q -f "$PIN"
git -C "$TREE" clean -q -fdx
test "$(git -C "$TREE" rev-parse HEAD)" = "$PIN"
test -z "$(git -C "$TREE" status --porcelain)"
echo "arvore pinada OK: $PIN"

# Overlay dos arquivos reais deste repo sobre a arvore pinada.
# Quando a arvore for importada/submodule, este passo some.
cp "$DEFCONFIG" "$TREE/arch/arm64/configs/rodin_defconfig"
cp "$DTS" "$TREE/arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
# DTS consolidado inclui fragmentos mt6899*.dtsi (recursivo) e
# dt-bindings/pinctrl/mt6899-pinfunc.h: sem copiar, dtb nao compila
# na arvore pinada (includes nao existem upstream).
ndtsi=0
for f in "$ROOT"/arch/arm64/boot/dts/mediatek/mt6899*.dtsi; do
	test -s "$f" || { echo "FAIL dtsi ausente/vazio: $f" >&2; exit 1; }
	cp "$f" "$TREE/arch/arm64/boot/dts/mediatek/$(basename "$f")"
	ndtsi=$((ndtsi + 1))
done
[ "$ndtsi" -ge 1 ] || { echo "FAIL: nenhum mt6899*.dtsi" >&2; exit 1; }
mkdir -p "$TREE/include/dt-bindings/pinctrl"
test -s "$ROOT/include/dt-bindings/pinctrl/mt6899-pinfunc.h"
cp "$ROOT/include/dt-bindings/pinctrl/mt6899-pinfunc.h" \
	"$TREE/include/dt-bindings/pinctrl/mt6899-pinfunc.h"
# Drivers clk/pinctrl MT6899 deste repo + header de clock ids.
for f in drivers/clk/mediatek/clk-mt6899.c \
	drivers/clk/mediatek/clk-mt6899-apmixedsys.c \
	drivers/clk/mediatek/clk-mt6899-mmsys.c \
	drivers/pinctrl/mediatek/pinctrl-mt6899.c \
	drivers/pinctrl/mediatek/pinctrl-mt6899.h \
	drivers/pinctrl/mediatek/pinctrl-mt6899-iocfg.h \
	drivers/pinctrl/mediatek/pinctrl-mt6899-pinfunc.h \
	drivers/pinctrl/mediatek/pinctrl-mt6899-fields.h \
	drivers/pinctrl/mediatek/pinctrl-mt6899-iocfg-sparse.h \
	drivers/pinctrl/mediatek/pinctrl-mt6899-iocfg-pull.h \
	drivers/pinctrl/mediatek/mtk-eint-mt6899.c \
	drivers/pinctrl/mediatek/mtk-eint-mt6899.h \
	drivers/leds/leds-aw21024.c \
	drivers/cpufreq/mediatek-cpufreq-hw.c \
	drivers/mfd/mt6375-rodin.c \
	drivers/mfd/mt6375-rodin.h \
	drivers/mfd/mt6363-rodin.c \
	drivers/mfd/mt6363-rodin.h \
	include/dt-bindings/clock/mt6899-clk.h \
	include/dt-bindings/clock/mt6899-mmsys-clk.h \
	drivers/input/touchscreen/focaltech-ft3683g.c \
	drivers/input/touchscreen/focaltech-ft3683g.h \
	drivers/input/touchscreen/goodix-gt9916r.c \
	drivers/input/touchscreen/goodix-gt9916r.h \
	drivers/input/touchscreen/rodin-touch-dual.h \
	drivers/gpu/drm/mediatek/mtk_dsi_mt6899.c \
	drivers/gpu/drm/mediatek/mtk_dsi_mt6899.h \
	drivers/gpu/drm/mediatek/mtk_disp_dsc_mt6899.c \
	drivers/gpu/drm/mediatek/mtk_disp_dsc_mt6899.h \
	drivers/phy/mediatek/phy-mtk-mipi-dphy-mt6899.c \
	drivers/phy/mediatek/phy-mtk-mipi-dphy-mt6899.h \
	drivers/phy/mediatek/phy-mtk-mipi-tx-pll-mt6899.c \
	drivers/phy/mediatek/phy-mtk-mipi-tx-pll-mt6899.h \
	drivers/thermal/mt6899-lvts.c \
	drivers/thermal/mt6899-lvts.h \
	drivers/thermal/mt6899-lvts-gate.h \
	drivers/thermal/mt6899-lvts-calib.h \
	drivers/thermal/mt6899-lvts-convert.h \
	drivers/thermal/mt6899-lvts-arm.h \
	drivers/nfc/nfc-mt6899-rodin.c \
	drivers/nfc/nfc-mt6899-rodin-gate.h \
	drivers/input/rodin-fingerprint.c \
	drivers/input/rodin-fingerprint-gate.h \
	drivers/iommu/mtk-iommu-smi-mt6899.c \
	drivers/iommu/mtk-iommu-smi-mt6899.h; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
# Charger MT6363 + sensores IIO rodin compile-only (lane10
# noite-0621): fonte copiada p/ o objeto avulso compilar com o
# simbolo off; failclosed_probe.h e o header local dos sensores.
for f in drivers/power/supply/mt6363-charger-rodin.c \
	drivers/power/supply/mt6363-charger-gate.h \
	drivers/power/supply/rodin-battery-diag.c \
	drivers/power/supply/rodin-battery-gate.h \
	drivers/iio/sensors/rodin-mt6899-sensors.c \
	drivers/iio/sensors/rodin-sensorhub.c \
	drivers/iio/sensors/rodin-sensorhub-gate.h \
	include/rodin/failclosed_probe.h; do
	test -s "$ROOT/$f"
	mkdir -p "$TREE/$(dirname "$f")"
	cp "$ROOT/$f" "$TREE/$f"
done
# SCP/sensorhub: fonte copiada p/ compile-check do objeto avulso
# (simbolo off, no DTS disabled, probe recusa -ENODEV).
for f in drivers/remoteproc/mtk_scp_mt6899.c \
	drivers/remoteproc/mtk_scp_mt6899.h; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
# GPU skeleton: fonte+Makefile copiados p/ compile-check do objeto
# avulso (simbolo off, no gpu disabled, probe recusa). Sem copiar,
# o alvo .o explicito morre ou, pior, some da lista sem prova.
mkdir -p "$TREE/drivers/gpu/rodin-mt6899-gpu"
for f in drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.c \
	drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.h \
	drivers/gpu/rodin-mt6899-gpu/Makefile; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
# Audio compile-only (noite-0621/03): fontes copiadas p/ o
# single-target .o com SOUND/SND/SND_SOC off e nos disabled;
# probe recusa -ENODEV/-EOPNOTSUPP, zero playback/DL0/FS19xx.
# MT6363 machine entra compile-only (B2-01, simbolo off).  A descida em
# sound/ e do inject abaixo (fail-closed, marcador unico).
mkdir -p "$TREE/sound/soc/mediatek/mt6899"
for f in sound/soc/mediatek/mt6899/mt6899-afe.c \
	sound/soc/mediatek/mt6899/rodin-mt6368-codec.c \
	sound/soc/mediatek/mt6899/rodin-aw882xx-amp.c \
	sound/soc/mediatek/mt6899/rodin-mt6899-mt6363.c \
	sound/soc/mediatek/mt6899/rodin-mt6899-mt6363.h \
	sound/soc/mediatek/mt6899/mt6899-afe.h \
	sound/soc/mediatek/mt6899/rodin-mt6368-aw882xx.h \
	sound/soc/mediatek/mt6899/Makefile; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
# CCCI modem skeleton sidecar (noite-0621/04): fonte+header e o
# fragmento Makefile como Makefile do subdir ccci/ (inexistente
# na pinada); simbolo off, nos disabled, probe -ENODEV. So
# compile-only do objeto abaixo, nunca linka nem vira .ko.
mkdir -p "$TREE/drivers/misc/mediatek/ccci"
for f in drivers/misc/mediatek/ccci/mtk-ccci-mt6899.c \
	drivers/misc/mediatek/ccci/mtk-ccci-mt6899.h; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
test -s "$ROOT/drivers/misc/mediatek/ccci/Makefile.mt6899-ccci"
cp "$ROOT/drivers/misc/mediatek/ccci/Makefile.mt6899-ccci" \
	"$TREE/drivers/misc/mediatek/ccci/Makefile"
# Suspend skeleton compile-only: fonte + fragmento Makefile como
# Makefile do subdir suspend/ (inexistente na pinada); simbolo
# off, no disabled, probe -EOPNOTSUPP. So o objeto abaixo,
# nunca linka nem vira .ko (conferido pos-Image). HW=0.
mkdir -p "$TREE/drivers/misc/mediatek/suspend"
test -s "$ROOT/drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c"
cp "$ROOT/drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c" \
	"$TREE/drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c"
test -s "$ROOT/drivers/misc/mediatek/suspend/mt6899-suspend-gate.h"
cp "$ROOT/drivers/misc/mediatek/suspend/mt6899-suspend-gate.h" \
	"$TREE/drivers/misc/mediatek/suspend/mt6899-suspend-gate.h"
test -s "$ROOT/drivers/misc/mediatek/suspend/Makefile.mt6899-suspend"
cp "$ROOT/drivers/misc/mediatek/suspend/Makefile.mt6899-suspend" \
	"$TREE/drivers/misc/mediatek/suspend/Makefile"
# UFS+USB skeletons compile-only (lane05 noite-1035): fontes
# copiadas p/ o objeto avulso compilar com simbolo off; sem cp
# + inject + OBJECTS os .c nunca compilavam e o pin not-set do
# defconfig passava por ausencia (fail-open). failclosed_probe.h
# ja copiado acima. HW=0, nos disabled, probe -ENODEV.
for f in drivers/ufs/host/ufs-mt6899.c \
	drivers/ufs/host/ufs-mt6899-gate.h \
	include/rodin/usb_role_gate.h \
	include/rodin/usb_mtu3_gate.h \
	drivers/usb/host/rodin-mt6899-usb.c \
	drivers/phy/mediatek/phy-mtk-xsphy-mt6899.c; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
# Camera skeleton compile-only (lane18): fontes copiadas p/ o
# objeto avulso compilar com o simbolo off; sem cp + inject +
# OBJECTS o .c nunca compilava e o guard de probe (sensor/PHY/
# clocks/supplies) apodrecia sem prova. Nos disabled, HW=0.
mkdir -p "$TREE/drivers/media/platform/mediatek/mt6899-rodin-camera"
for f in drivers/media/platform/mediatek/mt6899-rodin-camera/rodin_camera.c \
	drivers/media/platform/mediatek/mt6899-rodin-camera/rodin_camera_policy.h \
	drivers/media/platform/mediatek/mt6899-rodin-camera/rodin_camera_seq_gate.h \
	drivers/media/platform/mediatek/mt6899-rodin-camera/Makefile; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
# Wifi-bt compile-only (lane19): fonte+header+Makefile do subdir
# copiados p/ o objeto avulso compilar com simbolo off; descida
# e Kconfig sao do inject abaixo. Nos disabled, guard
# firmware/WMT recusa bind, sem blob. HW=0.
mkdir -p "$TREE/drivers/net/wireless/mediatek/mt6899-wifi-bt"
for f in drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.c \
	drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.h \
	drivers/net/wireless/mediatek/mt6899-wifi-bt/Makefile; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
# Lane9: 2o esqueleto wifi-bt (rodin/) idem compile-only; era
# orfao sem cp/inject/OBJECTS e nunca compilava. HW=0.
mkdir -p "$TREE/drivers/net/wireless/mediatek/rodin"
for f in drivers/net/wireless/mediatek/rodin/rodin_connsys_wifi_bt.c \
	drivers/net/wireless/mediatek/rodin/Makefile; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
# GPS/connsys compile-only (lanes-2105/03): fontes copiadas p/
# os objetos avulsos compilarem com MTK_CONNSYS_MT6899 e
# RODIN_CONNSYS_NMEA off (pins not-set no defconfig); sem cp +
# inject + OBJECTS os .c so ficavam na lista LATENT (fonte/
# fragmento conferidos, nada compilado) e gps-connsys:build
# era parcial pelo criterio estrito. connectivity/ nao existe
# na pinada (fragmento vira Makefile do subdir, idem ccci/);
# gnss/ existe upstream, Makefile/Kconfig sao do inject.
# Nos consys disabled, probe -EOPNOTSUPP, parser puro sem
# UART/firmware/power. Compilar != habilitar, HW=0.
mkdir -p "$TREE/drivers/misc/mediatek/connectivity"
for f in drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c \
	drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.h; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
test -s "$ROOT/drivers/misc/mediatek/connectivity/Makefile.mt6899-connsys"
cp "$ROOT/drivers/misc/mediatek/connectivity/Makefile.mt6899-connsys" \
	"$TREE/drivers/misc/mediatek/connectivity/Makefile"
mkdir -p "$TREE/drivers/gnss"
for f in drivers/gnss/rodin-connsys-nmea.c \
	drivers/gnss/rodin-connsys-nmea.h \
	drivers/gnss/rodin-gps-gate.c \
	drivers/gnss/rodin-gps-driver.c \
	drivers/gnss/rodin-gps-gate.h \
	drivers/gnss/rodin_gnss.c; do
	test -s "$ROOT/$f"
	cp "$ROOT/$f" "$TREE/$f"
done
# WDT MT6899 skeleton compile-only (B1-05): fonte+gate copiados
# p/ o objeto avulso compilar com WDT_MT6899_RODIN off (pin
# not-set); descida watchdog/ ja provada pelo mtk_wdt.o. No
# disabled, probe recusa, zero kick/nowayout. HW=0.
for f in drivers/watchdog/mtk-wdt-mt6899-rodin.c \
	drivers/watchdog/mtk-wdt-mt6899-rodin-gate.h; do
	test -s "$ROOT/$f"
	mkdir -p "$TREE/$(dirname "$f")"
	cp "$ROOT/$f" "$TREE/$f"
done
# Kconfig/Makefile: injeta os fragmentos MT6899 na arvore pinada.
# Idempotente e fail-closed: marcador ausente ou simbolo duplicado
# derruba o build em vez de linkar pela metade.
python3 "$ROOT/scripts/ci/inject_mt6899_overlay.py" "$ROOT" "$TREE"

# Fail-closed anti-regressao (CI 0d7e6b9): todo obj- do fragmento clk
# tem que ter o .c copiado no overlay, senao make morre "No rule to
# make target" so depois de ~15 min de build.
# Fragmento vazio/renomeado nao pode passar vacuo: contagem >= 1
# por fragmento (antes 0 iteracoes = PASS, fail-open).
for spec in "drivers/clk/mediatek/Makefile.mt6899:drivers/clk/mediatek" \
	"drivers/gpu/drm/mediatek/Makefile.mt6899-dsi:drivers/gpu/drm/mediatek" \
	"drivers/gpu/drm/mediatek/Makefile.mt6899-disp-dsc:drivers/gpu/drm/mediatek" \
	"drivers/phy/mediatek/Makefile.mt6899-mipi-dphy:drivers/phy/mediatek" \
	"drivers/remoteproc/Makefile.mt6899-scp:drivers/remoteproc"; do
	mkfrag="${spec%%:*}"; dir="${spec#*:}"; nobj_overlay=0
	for obj in $(sed -n 's/^obj-[^[:space:]]*[[:space:]]*+=[[:space:]]*//p' "$ROOT/$mkfrag"); do
		test -s "$TREE/$dir/${obj%.o}.c" || { echo "FAIL overlay: $obj sem fonte copiada" >&2; exit 1; }
		nobj_overlay=$((nobj_overlay + 1))
	done
	[ "$nobj_overlay" -ge 1 ] || { echo "FAIL overlay: $mkfrag sem obj- (guarda vacua)" >&2; exit 1; }
done
# PHY MIPI D-PHY fail-closed: simbolo OFF pinado no defconfig (a
# guarda de simbolos abaixo reprova =y/=m), nos DTS disabled.
grep -qxF "# CONFIG_PHY_MTK_MIPI_DPHY_MT6899 is not set" "$DEFCONFIG" || { echo "FAIL defconfig: PHY_MTK_MIPI_DPHY_MT6899 tem que ficar OFF (NAO-FLASHABLE)" >&2; exit 1; }
MK="$TREE/arch/arm64/boot/dts/mediatek/Makefile"
grep -qxF 'dtb-$(CONFIG_ARCH_MEDIATEK) += mt6899-rodin.dtb' "$MK" ||
	echo 'dtb-$(CONFIG_ARCH_MEDIATEK) += mt6899-rodin.dtb' >>"$MK"

mkdir -p "$OUT"
rm -f "$OUT/.config" "$OUT/System.map" \
	"$OUT/arch/arm64/boot/Image" \
	"$OUT/arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb"
# Host tools com gcc/g++ do sistema: LLVM=-18 derivaria
# HOSTCXX=clang++-18, que o preflight nao garante no runner.
# Alvo segue clang/LLVM (CFI/SCS); isto nao e fallback GCC.
# HOSTLDFLAGS=-fuse-ld=bfd e obrigatorio com HOSTCC=gcc: com
# LLVM=-18 o Makefile pinado injeta -fuse-ld=lld (sem sufixo) em
# KBUILD_HOSTLDFLAGS se nenhum -fuse-ld= vier de fora; o gcc
# hosted so tem ld.lld-18 e o collect2 morre "cannot find 'ld'"
# no fixdep (ci-build/qemu-smoke ff917a2). Host usa ld GNU (bfd);
# alvo segue clang/ld.lld-18 (LD do LLVM, intocado).
MAKE=(make -C "$TREE" O="$OUT" ARCH=arm64 "LLVM=${LLVM_SUFFIX:-1}"
	HOSTCC=gcc HOSTCXX=g++ HOSTLDFLAGS=-fuse-ld=bfd
	CROSS_COMPILE="${CROSS_COMPILE:-aarch64-linux-gnu-}")
# CCACHE=1 (runner Modal, Volume persistente): mesmo clang, cache de objeto.
if [ "${CCACHE:-0}" = 1 ]; then
	command -v ccache >/dev/null || { echo "FAIL preflight: ccache ausente" >&2; exit 1; }
	MAKE+=("CC=ccache clang$LLVM_SUFFIX")
fi

"${MAKE[@]}" rodin_defconfig

# Fail-closed: todo simbolo pedido tem que sobreviver ao Kconfig.
fail=0
while IFS= read -r line; do
	case "$line" in
	CONFIG_*=m)
		# =m pedido pode resolver =y (select/deps): mais forte, ok.
		# Ausente/not-set = simbolo morto ou dep desligada: FAIL.
		sym=${line%%=*}
		if ! grep -qxE "$sym=[ym]" "$OUT/.config"; then
			echo "FAIL defconfig: $line descartado pelo Kconfig" >&2
			fail=1
		fi
		;;
	CONFIG_*=*)
		if ! grep -qxF "$line" "$OUT/.config"; then
			echo "FAIL defconfig: $line descartado/alterado pelo Kconfig" >&2
			fail=1
		fi
		;;
	"# CONFIG_"*" is not set")
		# Pin fail-closed: ausente do .config tambem e off (dep
		# desligada omite a linha); FAIL so se ligou =y/=m.
		sym=${line#\# }; sym=${sym%% *}
		case "$sym" in
		CONFIG_CEC_CORE|CONFIG_IOMMU_SUPPORT|CONFIG_IOMMU_DMA|\
		CONFIG_IOMMU_DEFAULT_DMA_STRICT|\
		CONFIG_IOMMU_IO_PGTABLE_LPAE)
			;; # promptless select/default: allowlist registra
		*)
		if grep -qxE "$sym=[ym]" "$OUT/.config"; then
			echo "FAIL defconfig: $line violado no .config" >&2
			fail=1
		fi
		;;
		esac
		;;
	''|'#'*) ;; # vazio/comentario comum
	*)
		echo "FAIL defconfig: linha malformada ignorada seria fail-open: $line" >&2
		fail=1
		;;
	esac
done <"$DEFCONFIG"
# USB serial/ACM estrangeiro: select/default invisivel nao pode
# ligar a familia sem pin (ttyUSB/ttyACM sem dongle provado).
if grep -qE '^CONFIG_USB_(SERIAL(_[A-Z0-9_]+)?|ACM)=[ym]$' "$OUT/.config"; then
	echo "FAIL defconfig: USB serial/ACM estrangeiro resolvido =y/=m" >&2
	fail=1
fi
# Selecionados por ARCH_MEDIATEK, nao pedidos no defconfig:
# COMMON_CLK_MEDIATEK=y tem que vir do select do COMMON_CLK_MT6899.
# ARM_GIC=y e o driver v2 (select do ARCH_MEDIATEK); o DTS e
# arm,gic-v3, entao o assert que importa e ARM_GIC_V3=y (select
# incondicional do ARM64 hoje -- se cair, tem que derrubar aqui).
for sym in CONFIG_MTK_TIMER=y CONFIG_ARM_GIC=y CONFIG_ARM_GIC_V3=y CONFIG_EINT_MTK_MT6899=y CONFIG_PINCTRL=y CONFIG_COMMON_CLK_MEDIATEK=y CONFIG_COMMON_CLK_MEDIATEK_FHCTL=y; do
	if ! grep -qxF "$sym" "$OUT/.config"; then
		echo "FAIL defconfig: select esperado ausente: $sym" >&2
		fail=1
	fi
done
# Filesystems de boot (ext4/f2fs/erofs) + fscrypt/verity: asserts no
# .config resolvido, nao so no defconfig. Simbolo que vive so de
# default/select (EROFS_FS_ZIP, F2FS_FS_LZ4, inline-crypt, CE_BLK)
# sumir por mudanca de default upstream = FAIL, nunca mount quebrado
# com CI verde. Todos =y: modulo nao monta root/userdata/system.
for sym in CONFIG_EXT4_FS=y CONFIG_EXT4_FS_POSIX_ACL=y \
	CONFIG_EXT4_FS_SECURITY=y CONFIG_F2FS_FS=y CONFIG_F2FS_FS_XATTR=y \
	CONFIG_F2FS_FS_POSIX_ACL=y CONFIG_F2FS_FS_SECURITY=y \
	CONFIG_F2FS_FS_COMPRESSION=y CONFIG_F2FS_FS_LZO=y \
	CONFIG_F2FS_FS_LZORLE=y CONFIG_F2FS_FS_LZ4=y \
	CONFIG_F2FS_FS_LZ4HC=y CONFIG_F2FS_FS_ZSTD=y \
	CONFIG_EROFS_FS=y CONFIG_EROFS_FS_XATTR=y \
	CONFIG_EROFS_FS_POSIX_ACL=y CONFIG_EROFS_FS_SECURITY=y \
	CONFIG_EROFS_FS_ZIP=y CONFIG_EROFS_FS_ZIP_LZMA=y \
	CONFIG_EROFS_FS_ZIP_DEFLATE=y CONFIG_EROFS_FS_ZIP_ZSTD=y \
	CONFIG_EROFS_FS_BACKED_BY_FILE=y CONFIG_EROFS_FS_PCPU_KTHREAD=y \
	CONFIG_FS_ENCRYPTION=y CONFIG_FS_ENCRYPTION_INLINE_CRYPT=y \
	CONFIG_BLK_INLINE_ENCRYPTION=y \
	CONFIG_BLK_INLINE_ENCRYPTION_FALLBACK=y CONFIG_FS_VERITY=y \
	CONFIG_DM_VERITY=y CONFIG_LZ4_DECOMPRESS=y \
	CONFIG_ZSTD_DECOMPRESS=y CONFIG_XZ_DEC_MICROLZMA=y \
	CONFIG_CRYPTO_AES_ARM64_CE_BLK=y; do
	if ! grep -qxF "$sym" "$OUT/.config"; then
		echo "FAIL defconfig: filesystem boot ausente no .config: $sym" >&2
# Trace/perf fail-closed no .config RESOLVIDO, nao so no defconfig:
# simbolo ausente do defconfig pode ligar por default/select do
# Kconfig (PERF_EVENTS default y if PROFILING=y; ARM_PMU default y
# -> HW_PERF_EVENTS/ARM_PMUV3) e o loop acima nao o ve. Qualquer
# um destes =y/=m derruba o build; religar exige decisao explicita
# no defconfig e nesta lista, nunca default silencioso.
	fi
done
for sym in CONFIG_PERF_EVENTS CONFIG_HW_PERF_EVENTS CONFIG_ARM_PMU \
	CONFIG_ARM_PMUV3 CONFIG_KPROBE_EVENTS CONFIG_UPROBE_EVENTS \
	CONFIG_BPF_EVENTS CONFIG_FTRACE CONFIG_FUNCTION_TRACER; do
	if grep -qxE "$sym=[ym]" "$OUT/.config"; then
		echo "FAIL trace/perf: $sym ligado no .config resolvido (fail-closed, NAO-FLASHABLE)" >&2
		fail=1
	fi
done
# .config resolvido tambem nao pode ressuscitar EFI/ACPI via default
# ou select de outro simbolo (seed off sozinho nao prova o resolvido).
if grep -qxE 'CONFIG_(ACPI|EFI)=[ym]' "$OUT/.config"; then
	echo "FAIL defconfig: CONFIG_ACPI/EFI ligado no .config resolvido" >&2
	fail=1
fi
# Thermal estrangeiro/generico (lane1843): pin ausente nao era
# conferido e =y passava como 'pedido que sobreviveu'. Exige pin
# exato no defconfig E ausencia no .config resolvido (select/
# default invisivel tambem reprova). NAO-FLASHABLE, HW=0.
for sym in CONFIG_THERMAL_MMIO CONFIG_PCIE_THERMAL \
	CONFIG_THERMAL_CORE_TESTING CONFIG_THERMAL_DEBUGFS; do
	if ! grep -qxF "# $sym is not set" "$DEFCONFIG"; then
		echo "FAIL defconfig: pin ausente: # $sym is not set" >&2
		fail=1
	fi
	if grep -qxE "$sym=[ym]" "$OUT/.config"; then
		echo "FAIL defconfig: $sym ligado no .config (sem provider)" >&2
		fail=1
	fi
done
# Irqchip estrangeiro nunca resolvido (lane1853): pin removido do
# defconfig nao pode religar via select/default invisivel.
if grep -qxE 'CONFIG_XILINX_INTC=[ym]' "$OUT/.config"; then
	echo "FAIL defconfig: CONFIG_XILINX_INTC ligado sem no xlnx no MT6899" >&2
	fail=1
fi
# Sysirq/cirq MTK sem no no DTS (reposicao-1742/07): o arm,gic-v3 e
# o unico controlador; select/default invisivel nao liga roteador
# orfao. Hoje fora do resolved-config-allowlist (off resolvido).
if grep -qxE 'CONFIG_MTK_(SYSIRQ|CIRQ)=[ym]' "$OUT/.config"; then
	echo "FAIL defconfig: CONFIG_MTK_SYSIRQ/CIRQ ligado sem no sysirq/cirq no MT6899" >&2
	fail=1
fi
# Devfreq estrangeiro: provider/event de outro SoC nao nasce no
# .config por select/default/COMPILE_TEST sem pin (texto nao ve).
for sym in CONFIG_ARM_EXYNOS_BUS_DEVFREQ CONFIG_ARM_HISI_UNCORE_DEVFREQ \
		CONFIG_ARM_IMX_BUS_DEVFREQ CONFIG_ARM_IMX8M_DDRC_DEVFREQ \
		CONFIG_ARM_TEGRA_DEVFREQ CONFIG_ARM_RK3399_DMC_DEVFREQ \
		CONFIG_ARM_SUN8I_A33_MBUS_DEVFREQ CONFIG_DEVFREQ_EVENT_EXYNOS_NOCP \
		CONFIG_DEVFREQ_EVENT_EXYNOS_PPMU CONFIG_DEVFREQ_EVENT_ROCKCHIP_DFI; do
	if grep -qxE "$sym=[ym]" "$OUT/.config"; then
		echo "FAIL defconfig: devfreq estrangeiro $sym no .config" >&2
		fail=1
	fi
done
# SoundWire estrangeiro (lane1867): sem no DTS nem provider MT6899;
# bus QCOM + codecs WCD/WSA do seed nao voltam por select/default
# mesmo se o pin sair do defconfig. Zero playback/HW.
for sym in CONFIG_SOUNDWIRE CONFIG_SOUNDWIRE_QCOM \
	CONFIG_SND_SOC_WCD937X_SDW CONFIG_SND_SOC_WCD939X_SDW \
	CONFIG_SND_SOC_WSA881X CONFIG_SND_SOC_WSA883X CONFIG_SND_SOC_WSA884X; do
	if grep -qxE "$sym=[ym]" "$OUT/.config"; then
		echo "FAIL defconfig: SoundWire estrangeiro ligado: $sym" >&2; fail=1
	fi
done
# Input-ext residual (lane1906): default/select nao pode religar os
# pins no .config resolvido (ATKBD/INPUT_LEDS sao default-on vanilla).
for sym in CONFIG_KEYBOARD_ATKBD CONFIG_INPUT_LEDS CONFIG_INPUT_MOUSEDEV CONFIG_INPUT_JOYDEV CONFIG_INPUT_TABLET CONFIG_GAMEPORT; do
	if grep -qxE "$sym=[ym]" "$OUT/.config"; then
		echo "FAIL input-ext: $sym ligado no .config resolvido" >&2
		fail=1
	fi
done
test "$fail" -eq 0
# regulator-ext-l1839: HW=0, nenhum provider REGULATOR_* pode resolver
# =y/=m no .config (estrangeiro via defconfig, default ou select; pin
# apagado nao escapa). Core CONFIG_REGULATOR sem sufixo nao casa.
if grep -qE '^CONFIG_REGULATOR_[A-Z0-9_]+=[ym]$' "$OUT/.config"; then
	echo "FAIL regulator: provider REGULATOR_* ligado no .config resolvido (HW=0):" >&2
	grep -E '^CONFIG_REGULATOR_[A-Z0-9_]+=[ym]$' "$OUT/.config" >&2
	exit 1
fi
# /regulator-ext-l1839
# default/select: estrangeiro ressuscitado no .config resolvido
# reprova mesmo se a linha sumir do defconfig (sem linha, a guarda
# acima nao tem o que conferir).
python3 "$ROOT/scripts/check-rodin-led-estrangeiro-disabled.py" --resolved "$OUT/.config"
echo "defconfig OK: todos os simbolos resolveram"
# Latente ligado via select/default de outro simbolo tambem e FAIL:
# nao basta estar fora do defconfig, tem que estar fora do .config.
for entry in "${LATENT[@]}"; do
	sym="${entry%%|*}"
	if grep -qxE "CONFIG_$sym=y" "$OUT/.config" || { grep -qxE "CONFIG_$sym=m" "$OUT/.config" && [ "$sym" != TOUCHSCREEN_FOCALTECH_FT3683G ] && [ "$sym" != LEDS_AW21024 ]; }; then
		echo "FAIL latente: CONFIG_$sym ligado no .config (sem prova/HW)" >&2; exit 1
	fi
done
echo "latentes OK: nenhum simbolo ligado no .config"
# NFC/fingerprint estrito: ausencia no .config mascarava
# simbolo inexistente (fragmento fora do overlay); os dois
# tem que existir resolvidos como not-set exato, HW=0.
for sym in "# CONFIG_NFC_MT6899_RODIN is not set" \
	"# CONFIG_INPUT_RODIN_FINGERPRINT is not set"; do
	grep -qxF "$sym" "$OUT/.config" || {
		echo "FAIL nfc-fp: $sym ausente do .config (overlay/defconfig divergiu)" >&2
		exit 1
	}
done
echo "nfc-fp OK: NFC_MT6899_RODIN/INPUT_RODIN_FINGERPRINT not-set presentes"
# GPU skeleton estrito (idem LVTS): simbolo injetado tem que
# resolver not-set exato; ausencia = inject quebrou e o pin do
# defconfig voltou a passar por ausencia. Panthor segue =m no
# defconfig/fragmento (checker acima), Panfrost nunca.
grep -qxF "# CONFIG_RODIN_MT6899_GPU is not set" "$OUT/.config" || {
	echo "FAIL gpu: RODIN_MT6899_GPU nao resolveu not-set exato" >&2
	exit 1
}
# CCCI skeleton estrito (idem GPU): pai drivers/misc/mediatek/
# criado+ligado pelo inject; simbolo tem que resolver not-set
# exato no .config. Ausencia = inject/pai quebrou e o pin do
# fragmento skeleton voltou a passar por ausencia. HW=0.
grep -qxF "# CONFIG_MTK_CCCI_MT6899 is not set" "$OUT/.config" || {
	echo "FAIL ccci: MTK_CCCI_MT6899 nao resolveu not-set exato" >&2
	exit 1
}
echo "ccci OK: MTK_CCCI_MT6899 not-set exato, pai mediatek ligado"
# Suspend skeleton estrito (idem CCCI): simbolo injetado tem que
# resolver not-set exato no .config; ausencia = inject/pai
# quebrou e o pin do defconfig passou por ausencia. HW=0.
grep -qxF "# CONFIG_MTK_MT6899_SUSPEND_RODIN is not set" "$OUT/.config" || {
	echo "FAIL suspend: MTK_MT6899_SUSPEND_RODIN nao resolveu not-set exato" >&2
	exit 1
}
echo "suspend OK: MTK_MT6899_SUSPEND_RODIN not-set exato, pai mediatek ligado"
# GPS/connsys compile-only estrito (idem CCCI/GPU): simbolos
# injetados tem que resolver not-set exato no .config; ausencia
# = inject quebrou e os pins do defconfig voltam a passar por
# ausencia, com os objetos abaixo sem regra. HW=0.
for sym in "# CONFIG_MTK_CONNSYS_MT6899 is not set" \
	"# CONFIG_RODIN_CONNSYS_NMEA is not set"; do
	grep -qxF "$sym" "$OUT/.config" || {
		echo "FAIL gps-connsys: $sym ausente do .config (overlay/defconfig divergiu)" >&2
		exit 1
	}
done
echo "gps-connsys OK: MTK_CONNSYS_MT6899/RODIN_CONNSYS_NMEA not-set exatos"
# Lane9 wifi-bt/gnss estrito (idem CCCI): simbolos injetados tem
# que resolver not-set exato; ausencia = inject quebrou e os pins
# do defconfig passam por ausencia, objetos sem regra. HW=0.
for sym in "# CONFIG_RODIN_CONNSYS_WIFI_BT is not set" \
	"# CONFIG_RODIN_GNSS is not set" \
	"# CONFIG_MTK_WIFI_BT_MT6899 is not set"; do
	grep -qxF "$sym" "$OUT/.config" || {
		echo "FAIL lane9: $sym ausente do .config (overlay/defconfig divergiu)" >&2
		exit 1
	}
done
echo "lane9 OK: RODIN_CONNSYS_WIFI_BT/RODIN_GNSS/MTK_WIFI_BT_MT6899 not-set exatos"
# Wiring lote B estrito (idem NFC/GPU): simbolos injetados tem
# que resolver not-set exato; ausencia = inject quebrou e o
# pin do defconfig passou por ausencia. Bateria rota
# compile-only off (nunca =m: sem excecao LATENT/allowlist).
# Sensorhub (depends IIO off) e machine audio (SND_SOC off)
# sao invisiveis no .config: ausencia e o esperado, sem assert.
for sym in "# CONFIG_WDT_MT6899_RODIN is not set" \
	"# CONFIG_BATTERY_RODIN_DIAG is not set" \
	"# CONFIG_RODIN_GPS_GATE is not set"; do
	grep -qxF "$sym" "$OUT/.config" || {
		echo "FAIL wiring-B: $sym ausente do .config (overlay/defconfig divergiu)" >&2
		exit 1
	}
done
echo "wiring-B OK: WDT_MT6899_RODIN/BATTERY_RODIN_DIAG/RODIN_GPS_GATE not-set exatos"
# Thermal/LVTS fail-closed estrito: o pin generico acima aceita
# ausencia como off, o que mascarava simbolo inexistente (overlay
# sem thermal). Aqui ausencia e FAIL: THERMAL_OF/STEP_WISE tem que
# resolver =y (espelho do fragmento cpufreq-cooling; zonas e no
# seguem disabled, zero cooling-maps) e o esqueleto LVTS tem que
# existir no Kconfig resolvido como "not set" exato.
for sym in CONFIG_THERMAL_OF=y CONFIG_THERMAL_GOV_STEP_WISE=y \
	"# CONFIG_MTK_MT6899_LVTS_THERMAL is not set"; do
	grep -qxF "$sym" "$OUT/.config" || {
		echo "FAIL thermal: $sym ausente do .config (overlay/defconfig divergiu)" >&2
		exit 1
	}
done
for sym in CONFIG_CPU_THERMAL CONFIG_DEVFREQ_THERMAL \
	CONFIG_CPU_IDLE_THERMAL CONFIG_MTK_LVTS_THERMAL \
	CONFIG_THERMAL_EMULATION CONFIG_THERMAL_GOV_USER_SPACE; do
	if grep -qxE "$sym=[ym]" "$OUT/.config"; then
		echo "FAIL thermal: $sym ligado sem cooler/sensor provado" >&2
		exit 1
	fi
done
echo "thermal OK: THERMAL_OF/STEP_WISE=y, LVTS not-set presente, zero cooling"
# Hwmon estrito no .config resolvido: ausencia nao e off
# (default y), e filho default-y/select nao pode ressuscitar
# fora do defconfig (loop generico so confere linhas pedidas).
# SENSORS_ISL29018 (IIO) entra na familia: segue off, sem no.
grep -qxF "# CONFIG_HWMON is not set" "$OUT/.config" || {
	echo "FAIL hwmon: HWMON nao esta not-set exato no .config" >&2; exit 1; }
if grep -qE '^CONFIG_(HWMON|THERMAL_HWMON|SENSORS_[A-Z0-9_]+)=[ym]$' "$OUT/.config"; then
	echo "FAIL hwmon: simbolo hwmon/sensor ligado sem driver provado:" >&2
	grep -E '^CONFIG_(HWMON|THERMAL_HWMON|SENSORS_[A-Z0-9_]+)=[ym]$' "$OUT/.config" >&2
	exit 1
fi
echo "hwmon OK: HWMON not-set exato, zero THERMAL_HWMON/SENSORS_*"
# lane1821-gate-inicio: ausencia no defconfig era fail-open --
# default/select/fragmento ligando staging/binder no .config
# resolvido tem que derrubar o job, nao virar Image com binder.
for sym in CONFIG_STAGING CONFIG_GREYBUS CONFIG_GREYBUS_BEAGLEPLAY \
	CONFIG_ANDROID_BINDER_IPC CONFIG_ANDROID_BINDER_IPC_RUST \
	CONFIG_ANDROID_BINDERFS CONFIG_ANDROID_BINDER_ALLOC_KUNIT_TEST; do
	if grep -qxE "$sym=[ym]" "$OUT/.config"; then
		echo "FAIL lane1821: $sym ligado no .config (staging/binder OFF)" >&2; exit 1
	fi
done
if grep -q "^CONFIG_ANDROID_BINDER_DEVICES=" "$OUT/.config"; then
	echo "FAIL lane1821: ANDROID_BINDER_DEVICES presente (binder ligado)" >&2; exit 1
fi
echo "staging/binder OFF OK (lane1821)"
# lane1821-gate-fim
# RTC estrangeiro residual (lane1851): simbolo ausente do defconfig
# (RTC_DRV_OPTEE/MT7622/MT2712/GOLDFISH/TEST sem pin, ACPI_TAD sem
# RTC_ no nome) liga por select/default/def_tristate -- ex. fragmento
# Kconfig.mt6899 injetado acima, que checker nenhum le -- sem linha
# pedida p/ o loop acima auditar. Audita o .config RESOLVIDO: nenhum
# CONFIG_RTC_*/ACPI_TAD =[ym]; lib pura (RTC_LIB/MC146818_LIB, nao
# registra device) e a unica tolerada. HW=0, nada armado.
rtc_on="$(awk '/^CONFIG_(RTC_[A-Z0-9_]+|ACPI_TAD)=[ym]$/ && !/^CONFIG_RTC_(MC146818_)?LIB=/' "$OUT/.config")"
if [ -n "$rtc_on" ]; then
	echo "FAIL .config: RTC estrangeiro ligado por select/default:" >&2
	printf '%s\n' "$rtc_on" >&2
	exit 1
fi
echo ".config OK: nenhum RTC_*/ACPI_TAD ligado (HW=0)"

# Guarda do resolvido: a iteracao acima so ve linha presente no
# defconfig; ausente que liga por default/select era invisivel.
# check_resolved_config.py aplica deny + pin + allowlist snapshot
# sobre o .config inteiro, fail-closed (sem snapshot = FAIL).
# Bootstrap (1x, local build machine/CI): RODIN_ALLOWLIST_BOOTSTRAP=1 gera o
# snapshot em $OUT p/ revisao e commit; deny/pin valem mesmo assim.
RODIN_ALLOWLIST_BOOTSTRAP="${RODIN_ALLOWLIST_BOOTSTRAP:-0}"
case "$RODIN_ALLOWLIST_BOOTSTRAP" in 0|1) ;;
	*) echo "FAIL RODIN_ALLOWLIST_BOOTSTRAP invalido: '$RODIN_ALLOWLIST_BOOTSTRAP' (0|1)" >&2; exit 1;;
esac
RESOLVED_GUARD=(python3 "$ROOT/scripts/ci/check_resolved_config.py"
	--defconfig "$DEFCONFIG" --config "$OUT/.config"
	--allowlist "$ROOT/scripts/ci/resolved-config-allowlist.txt")
if [ "$RODIN_ALLOWLIST_BOOTSTRAP" = 1 ]; then
	RESOLVED_GUARD+=(--bootstrap-out "$OUT/resolved-config-allowlist.generated.txt")
fi
"${RESOLVED_GUARD[@]}"
# Touch estrangeiro via default/select nao nasce no resolvido:
# so BERLIN_SPI=m (+ CORE promptless do select). FT3683G e local
# do fragmento, nao entra no defconfig/CI vanilla.
touch_on="$(awk '/^CONFIG_TOUCHSCREEN_[A-Z0-9_]+=[ym]$/ && !/^CONFIG_TOUCHSCREEN_(GOODIX_BERLIN_(SPI|CORE)|FOCALTECH_FT3683G)=m$/' "$OUT/.config")"
if [ -n "$touch_on" ]; then
  echo "FAIL defconfig: touch estrangeiro no .config: $touch_on" >&2; exit 1
fi
# Hwmon familia estrita no .config resolvido (lane1898): pin
# off ausente e ok, mas default/select nao ressuscita nenhum
# *HWMON*/SENSORS_*/I8K/MAX31827 fora do defconfig (a regex
# antiga nao casava HWMON_VID/HWMON_DEBUG_CHIP).
if grep -qE '^CONFIG_([A-Z0-9_]*HWMON[A-Z0-9_]*|SENSORS_[A-Z0-9_]+|I8K|MAX31827|KHADAS_MCU_FAN_THERMAL)=[ym]$' "$OUT/.config"; then
	echo "FAIL hwmon: simbolo hwmon/sensor ligado sem driver provado:" >&2
	grep -E '^CONFIG_([A-Z0-9_]*HWMON[A-Z0-9_]*|SENSORS_[A-Z0-9_]+|I8K|MAX31827|KHADAS_MCU_FAN_THERMAL)=[ym]$' "$OUT/.config" >&2
	exit 1
fi
echo "hwmon OK: zero *HWMON*/SENSORS_* no .config resolvido"

OBJECTS=(
	drivers/tty/serial/8250/8250_mtk.o
	drivers/watchdog/mtk_wdt.o
	# WDT rodin compile-only (B1-05): simbolo off, no disabled.
	drivers/watchdog/mtk-wdt-mt6899-rodin.o
	# ufs-mediatek.o fora: SCSI_UFS_MEDIATEK off (PM off, fail-closed);
	# objeto upstream nem compila sem PM (dev_pm_info). Volta com PM.
	drivers/phy/mediatek/phy-mtk-xsphy.o
	# lane1756: mtu3/tphy =y linkariam no Image sem assert de objeto;
	# xhci-mtk/roles =m NUNCA compilam em `make Image` (sem modules).
	# Nomes conferidos nos Makefiles da arvore pinada 5e357b17.
	drivers/phy/mediatek/phy-mtk-tphy.o
	drivers/usb/mtu3/mtu3_plat.o
	drivers/usb/host/xhci-mtk.o
	drivers/usb/roles/class.o
	# UFS/USB skeletons compile-only (lane05 noite-1035): alvo .o
	# explicito compila com SCSI_UFS_MT6899_GATE/RODIN_MT6899_USB
	# off (pins not-set no defconfig); nao entra no Image nem
	# vira .ko (conferido pos-Image). Compilar != habilitar:
	# nos disabled, probe -ENODEV, zero escrita UFS, HW=0.
	drivers/ufs/host/ufs-mt6899.o
	drivers/usb/host/rodin-mt6899-usb.o
	# xsphy MT6899 compile-only: objeto explicito com
	# PHY_MTK_XSPHY_MT6899 off; sem isto o .c orfao nunca
	# compilava. Nao linka no Image nem vira .ko (pos-Image).
	drivers/phy/mediatek/phy-mtk-xsphy-mt6899.o
	# MMC_MTK=y: compila/link mas nos mmc1/mmc2 disabled, sem probe.
	drivers/mmc/host/mtk-sd.o
	drivers/clk/mediatek/clk-mt6899.o
	drivers/clk/mediatek/clk-mt6899-apmixedsys.o
	drivers/clk/mediatek/clk-mt6899-mmsys.o
	drivers/pinctrl/mediatek/pinctrl-mt6899.o
	# Touch spi1 CS0 (goodix/focaltech dual-source) + barramento:
	# =m nao compila no alvo Image, entao sem listar aqui o CI
	# verde nao prova nenhum dos dois drivers. No segue disabled,
	# compatible xiaomi,touch-spi sem bind: compilar != probe.
	drivers/spi/spi-mt65xx.o
	drivers/input/touchscreen/goodix_berlin_spi.o
	drivers/input/touchscreen/goodix_berlin_core.o
	drivers/input/touchscreen/focaltech-ft3683g.o
	# GT9916R skeleton compile-only: simbolo off, sem cp/inject
	# o .c nunca compilava (so LATENT/host header). Fora do
	# Image/.ko conferido pos-Image; no disabled, HW=0.
	drivers/input/touchscreen/goodix-gt9916r.o
	# USB =m sem objeto: USB_MON/USB_MASS_STORAGE resolviam no
	# Kconfig mas make Image nunca compila modulo; alvo .o
	# explicito prova usbmon/g_mass_storage na pinada. Nos USB
	# disabled, nada enumera/liga gadget, HW=0.
	drivers/usb/mon/usbmon.o
	drivers/usb/gadget/legacy/g_mass_storage.o
	# DSI skeleton compile-only: alvo .o explicito compila mesmo
	# com CONFIG_DRM_MEDIATEK_DSI_MT6899 off (pin not-set acima);
	# nao entra no Image nem vira .ko (conferido pos-Image).
	drivers/gpu/drm/mediatek/mtk_dsi_mt6899.o
	# DSC skeleton compile-only (lane11): idem DSI acima, com
	# CONFIG_DRM_MEDIATEK_DISP_DSC_MT6899 off (pin not-set);
	# nao entra no Image nem vira .ko (conferido pos-Image).
	drivers/gpu/drm/mediatek/mtk_disp_dsc_mt6899.o
	# GPU skeleton compile-only: alvo .o explicito compila mesmo
	# com CONFIG_RODIN_MT6899_GPU off (not-set exato acima); nao
	# entra no Image nem vira .ko (conferido pos-Image). Compilar
	# nao habilita: no disabled, probe -ENODEV/-EOPNOTSUPP, HW=0.
	drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.o
	drivers/phy/mediatek/phy-mtk-mipi-dphy-mt6899.o
	drivers/phy/mediatek/phy-mtk-mipi-tx-pll-mt6899.o
	drivers/leds/leds-aw21024.o
	# SCP: compile-check avulso, CONFIG_MTK_SCP_MT6899 off.
	drivers/remoteproc/mtk_scp_mt6899.o
	# LVTS: compile-only, CONFIG_MTK_MT6899_LVTS_THERMAL off e no
	# disabled (precedente DSI/SCP acima). Sem listar, o objeto
	# nunca compila e o CI verde nao prova termica-lvts:build;
	# gate.h copiado no overlay, senao mt6899-lvts.h nao compila.
	drivers/thermal/mt6899-lvts.o
	# CCCI skeleton compile-only (noite-0621/04): alvo .o explicito
	# compila com CONFIG_MTK_CCCI_MT6899 off (pin so no fragmento
	# skeleton, fora do defconfig); nao entra no Image nem .ko.
	drivers/misc/mediatek/ccci/mtk-ccci-mt6899.o
	# Suspend skeleton compile-only: alvo .o explicito compila com
	# CONFIG_MTK_MT6899_SUSPEND_RODIN off (pin not-set); nao entra
	# no Image nem vira .ko. No disabled, probe -EOPNOTSUPP, HW=0.
	drivers/misc/mediatek/suspend/mt6899-suspend-rodin.o
	# Camera skeleton compile-only (lane18): alvo .o explicito
	# compila com CONFIG_VIDEO_MT6899_RODIN_CAMERA off (assert
	# not-set acima); nao entra no Image nem vira .ko. Compilar
	# nao habilita: nos disabled, guard recusa sem sensor
	# remote-endpoint/PHY/clocks/supplies, probe -ENODEV, HW=0.
	drivers/media/platform/mediatek/mt6899-rodin-camera/rodin_camera.o
	# IOMMU/SMI: compile-only, CONFIG_MTK_MT6899_IOMMU_SMI off,
	# 42 nos disabled e core/SMI off; sem listar, o objeto nunca
	# compila e o CI verde nao prova iommu-smi:build.
	drivers/iommu/mtk-iommu-smi-mt6899.o
	# =m, DTS disabled: so compile-proof do variant MT6899 local;
	# sem overlay acima compilaria o .c upstream sem o compatible.
	drivers/cpufreq/mediatek-cpufreq-hw.o
	drivers/mfd/mt6375-rodin.o
	# MT6363: compile-only, simbolo off e nos disabled (idem LVTS).
	drivers/mfd/mt6363-rodin.o
	# Charger/sensores compile-only (lane10 noite-0621): simbolo
	# off e nos disabled; sem listar, nunca compilam. Gauge
	# BQ27XXX/BQ27XXX_I2C =m: make Image nao compila modulo,
	# objeto so prova aqui. Assert test -s/readelf no loop abaixo.
	drivers/power/supply/mt6363-charger-rodin.o
	drivers/power/supply/bq27xxx_battery.o
	drivers/power/supply/bq27xxx_battery_i2c.o
	drivers/iio/sensors/rodin-mt6899-sensors.o
	# Sensorhub+bateria diag compile-only (B2-04/B2-06 off).
	drivers/iio/sensors/rodin-sensorhub.o
	drivers/power/supply/rodin-battery-diag.o
	# NFC/fingerprint: compile-only, simbolos off e nos DTS
	# disabled, probe -ENODEV (precedente DSI/SCP/LVTS). Sem
	# listar, nenhum dos dois objetos nunca compila na pinada
	# e o CI verde nao prova os esqueletos; compilar != ligar.
	drivers/nfc/nfc-mt6899-rodin.o
	drivers/input/rodin-fingerprint.o
	# Wifi-bt compile-only (lane19): alvo .o explicito compila
	# com CONFIG_MTK_WIFI_BT_MT6899/CFG80211/BT off; nao entra
	# no Image nem vira .ko. Nos disabled, guard recusa bind.
	drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.o
	# Lane9: 2o wifi-bt + GNSS compile-only, simbolos off.
	drivers/net/wireless/mediatek/rodin/rodin_connsys_wifi_bt.o
	drivers/gnss/rodin_gnss.o
	# GPS/connsys compile-only (lanes-2105/03): alvos .o
	# explicitos compilam com MTK_CONNSYS_MT6899/
	# RODIN_CONNSYS_NMEA off (not-set exatos acima); nao
	# entram no Image nem viram .ko (conferido pos-Image).
	# Sem listar, so LATENT conferia fonte/fragmento e
	# gps-connsys:build nao tinha objeto .c compilado.
	drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.o
	drivers/gnss/rodin-connsys-nmea.o
	# GPS gate compile-only (B2-08): RODIN_GPS_GATE off.
	drivers/gnss/rodin-gps-gate.o
	drivers/gnss/rodin-gps-driver.o
	# Audio afe/codec/amp: compile-only, SOUND/SND/SND_SOC e
	# simbolos off, nos disabled; sem listar, as fontes nunca
	# compilam e o CI verde nao prova audio:build (HW=0).
	sound/soc/mediatek/mt6899/mt6899-afe.o
	sound/soc/mediatek/mt6899/rodin-mt6368-codec.o
	sound/soc/mediatek/mt6899/rodin-aw882xx-amp.o
	# Machine MT6363 compile-only (B2-01): simbolo off.
	sound/soc/mediatek/mt6899/rodin-mt6899-mt6363.o
	drivers/pinctrl/mediatek/mtk-eint-mt6899.o
	# I2C_MT65XX=m so resolvia no Kconfig, objeto nunca compilava:
	# CI verde nao provava o driver do barramento na pinada 7.3.
	# Nos i2c0/3/5/6/10/11 seguem disabled, nada faz probe.
	drivers/i2c/busses/i2c-mt65xx.o
	# Block/loop/dm: "make Image" nunca compila modulo, entao os =m
	# (zram/nbd/virtio_blk/md/dm-mirror/dm-zero) passavam sem prova
	# de compilacao e os =y sem objeto conferido. Alvos .o do pin
	# v7.3.11 (drivers/block/Makefile, drivers/md/Makefile): compila
	# built-in e modulo sem gerar .ko nem tocar storage real.
	drivers/block/loop.o
	drivers/block/brd.o
	drivers/block/ublk_drv.o
	drivers/block/nbd.o
	drivers/block/virtio_blk.o
	drivers/block/zram/zram.o
	drivers/md/dm.o
	drivers/md/dm-crypt.o
	drivers/md/dm-snap.o
	drivers/md/dm-verity-target.o
	drivers/md/dm-raid1.o
	drivers/md/dm-zero.o
	drivers/md/md.o
	# spi-mt65xx.o: prova que SPI_MT65XX=m compila (nos disabled,
	# sem probe); estrangeiros pinados off acima (lane1826).
)
# Lane11: DSI+DSC compile-only nao podem sumir de OBJECTS em
# silencio (CI verde sem compilar display = fail-open). Assert
# estatico antes do make; pos-Image confere fora do System.map.
for obj in drivers/gpu/drm/mediatek/mtk_dsi_mt6899.o \
	drivers/input/touchscreen/goodix-gt9916r.o \
	drivers/usb/mon/usbmon.o \
	drivers/usb/gadget/legacy/g_mass_storage.o \
	drivers/gpu/drm/mediatek/mtk_disp_dsc_mt6899.o \
	drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.o \
	drivers/gnss/rodin-connsys-nmea.o \
	drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.o \
	drivers/net/wireless/mediatek/rodin/rodin_connsys_wifi_bt.o \
	drivers/gnss/rodin_gnss.o \
	drivers/gnss/rodin-gps-gate.o \
	drivers/gnss/rodin-gps-driver.o \
	drivers/misc/mediatek/ccci/mtk-ccci-mt6899.o; do
	case " ${OBJECTS[*]} " in
	*" $obj "*) ;;
	*) echo "FAIL OBJECTS: $obj fora da lista (lane11)" >&2; exit 1 ;;
	esac
done
"${MAKE[@]}" -j"$JOBS" "${OBJECTS[@]}"
for obj in "${OBJECTS[@]}"; do
	test -s "$OUT/$obj"
	LC_ALL=C readelf -h "$OUT/$obj" | grep -q "Machine:.*AArch64"
	echo "objeto OK: $obj"
done
# GT9916R skeleton compile-only: probe EXATO no objeto (nao
# substring do berlin upstream); fora do Image/.ko abaixo.
GT9916R_OBJ="$OUT/drivers/input/touchscreen/goodix-gt9916r.o"
test -s "$GT9916R_OBJ"
if ! "llvm-nm$LLVM_SUFFIX" "$GT9916R_OBJ" | \
	grep -Eq '^[0-9a-f]+ [tT] gt9916r_probe$'; then
	echo "FAIL objeto GT9916R: gt9916r_probe exato ausente" >&2
	exit 1
fi
echo "objeto GT9916R OK: gt9916r_probe exato (compile-only)"
# UFS skeleton compile-only (lane28): prova o simbolo EXATO no
# objeto gerado, nao substring nem objeto de outro driver.
# Fora da Image (negativo System.map pos-Image segue valendo);
# compilar != habilitar, HW=0, zero escrita UFS.
UFS_OBJ="$OUT/drivers/ufs/host/ufs-mt6899.o"
test -s "$UFS_OBJ"
if ! "llvm-nm$LLVM_SUFFIX" "$UFS_OBJ" | \
	grep -Eq '^[0-9a-f]+ [tT] ufs_mt6899_probe$'; then
	echo "FAIL objeto UFS: ufs_mt6899_probe exato ausente de $UFS_OBJ" >&2
	exit 1
fi
echo "objeto UFS OK: ufs_mt6899_probe exato (compile-only, fora da Image)"
# Suspend skeleton compile-only: simbolo EXATO do probe no objeto
# (nao substring de outro driver); fora da Image, HW=0.
SUSPEND_OBJ="$OUT/drivers/misc/mediatek/suspend/mt6899-suspend-rodin.o"
test -s "$SUSPEND_OBJ"
if ! "llvm-nm$LLVM_SUFFIX" "$SUSPEND_OBJ" | \
	grep -Eq '^[0-9a-f]+ [tT] mt6899_suspend_probe$'; then
	echo "FAIL objeto suspend: mt6899_suspend_probe exato ausente de $SUSPEND_OBJ" >&2
	exit 1
fi
echo "objeto suspend OK: mt6899_suspend_probe exato (compile-only, fora da Image)"
# Quatro celulas nao (lane12, suspend>iommu-smi>gpu>ufs): nm real
# dos 4 objetos compile-only -> gate unico exige probe exato
# (gpu/iommu nao tinham assert nm) + zero simbolo de atuacao
# (suspend ops/cpuidle, domain/iova, drm/panfrost, ufshcd/scsi/
# blk/power). Compilar != habilitar; sem credito, HW=0.
mkdir -p "$OUT/quatro-celulas-nm"
"llvm-nm$LLVM_SUFFIX" "$SUSPEND_OBJ" > "$OUT/quatro-celulas-nm/suspend.nm"
# paths relativos: repetir o caminho completo do .o aqui mascararia
# o mutante "sem OBJECTS" dos checkers gpu/iommu (1a mencao removida)
(cd "$OUT/drivers/iommu" && "llvm-nm$LLVM_SUFFIX" mtk-iommu-smi-mt6899.o) \
	> "$OUT/quatro-celulas-nm/iommu-smi.nm"
(cd "$OUT/drivers/gpu/rodin-mt6899-gpu" && "llvm-nm$LLVM_SUFFIX" rodin_mt6899_gpu.o) \
	> "$OUT/quatro-celulas-nm/gpu.nm"
"llvm-nm$LLVM_SUFFIX" "$UFS_OBJ" > "$OUT/quatro-celulas-nm/ufs.nm"
test -s "$ROOT/scripts/check-rodin-quatro-celulas-offline.py"
python3 "$ROOT/scripts/check-rodin-quatro-celulas-offline.py" \
	--root "$ROOT" --nm-dir "$OUT/quatro-celulas-nm"

"${MAKE[@]}" -j"$JOBS" mediatek/mt6899-rodin.dtb
DTB="$OUT/arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb"
test -s "$DTB"
DECOMP="$(dtc -I dtb -O dts "$DTB")"
grep -q 'compatible = "mediatek,mt6577-uart"' <<<"$DECOMP"
grep -q 'compatible = "mediatek,mt6899-lvts"' <<<"$DECOMP" || {
	echo "FAIL dtc: no LVTS sumiu do DTB" >&2; exit 1; }
if grep -q 'cooling-maps' <<<"$DECOMP"; then
	echo "FAIL dtc: cooling-maps sem cooler provado (vendor=0)" >&2; exit 1
fi
if grep -qiE 'compatible = "[^"]*(hwmon|fan)' <<<"$DECOMP"; then
	echo "FAIL dtc: no hwmon/fan sem driver/sensor provado" >&2; exit 1
fi
okays="$(awk '/status = "okay"/{c++} END{print c+0}' <<<"$DECOMP")"
if [ "$okays" -ne 1 ]; then
	echo "FAIL dtc: esperado exatamente 1 status okay (uart0), veio $okays" >&2
	exit 1
fi
echo "dtc OK: mt6899-rodin.dtb, 1 okay (uart0)"
# SCP/sensorhub disabled no DTB compilado (check existia, nunca chamado).
sh "$ROOT/scripts/check-rodin-scp-sensorhub-disabled.sh" "$DTB"
# Idem build-rodin-dtb.sh: contagem de okays nao prova os 6 nos storage
# presentes+disabled nem defconfig sem BSG/MEDIATEK; guard no DTB real.
"$ROOT/scripts/check-rodin-storage-disabled.sh" "$DTB"
# Input/haptics: no sem status e habilitado por padrao no OF e nao
# entra na contagem de okay acima (KEYBOARD_GPIO=y sondaria no boot).
# Exigir gpio-keys + pwm-vibrator descritos e disabled no DTB.
printf '%s\n' "$DECOMP" | python3 "$ROOT/scripts/ci/check-rodin-input-haptics.py"
# Efuse/nvmem no DTB (lane1790): contar status="okay" nao pega no
# sem status (implicitamente okay) nem celula de calibracao. Um
# efuse@11f10000 mediatek,devinfo sem status + nvmem-cells no lvts
# manteria okays=1 e o CI verde com provider nao medido descrito.
# Grep no DTB descompilado (comentarios da fonte nao casam): zero
# celula/provider efuse e zero rail always/boot-on (vefuse incl.).
# Idem no otp@ com compatible mediatek,mt6899-efuse e
# #nvmem-cell-cells (reposicao-1742/08): passava no padrao antigo.
# nvmem-cell cobre cells/cell-names/#nvmem-cell-cells de uma vez.
if grep -qE 'nvmem-cell|mediatek,devinfo|mediatek,[a-z0-9-]*efuse|efuse@|otp@|lvts_e_data|regulator-always-on|regulator-boot-on' <<<"$DECOMP"; then
	echo "FAIL dtc: efuse/nvmem/always-on no DTB (fail-closed, HW=0)" >&2
	exit 1
fi
echo "dtc OK: zero efuse/nvmem/always-on no DTB"

# Image: clk/pinctrl =y tem que linkar no vmlinux, nao virar .ko.
"${MAKE[@]}" -j"$JOBS" Image
IMAGE="$OUT/arch/arm64/boot/Image"
test -s "$IMAGE"
test "$(od -An -tx1 -j56 -N4 "$IMAGE" | tr -d ' \n')" = "41524d64"
for sym in clk_mt6899_top_probe clk_mt6899_apmixed_probe clk_mt6899_mmsys_probe mt6899_pinctrl_probe mtk_eint_mt6899_validate; do
	if ! grep -q " $sym\$" "$OUT/System.map"; then
		echo "FAIL Image: simbolo $sym ausente do System.map" >&2
		exit 1
	fi
	echo "simbolo no Image OK: $sym"
done
if grep -q " mtk_dsi_mt6899_probe\$" "$OUT/System.map"; then
	echo "FAIL Image: DSI skeleton linkado com simbolo off (fail-open)" >&2
	exit 1
fi
# Ausencia de .ko: capturar rc do find separado (find|grep -q mascara
# erro de travessia como "ausente" = sucesso falso; ko_found vazio so
# prova ausencia se o find terminou rc=0).
# DSC compile-only (lane11): idem DSI, probe fora do Image/.ko.
if grep -q " mtk_disp_dsc_mt6899_probe\$" "$OUT/System.map"; then
	echo "FAIL Image: DSC skeleton linkado com simbolo off (fail-open)" >&2
	exit 1
fi
ko_found="$(find "$OUT" -name "mtk_disp_dsc_mt6899.ko" -print -quit)" || { echo "FAIL Image: find de 'mtk_disp_dsc_mt6899.ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
if [ -n "$ko_found" ]; then
	echo "FAIL Image: mtk_disp_dsc_mt6899.ko existe com simbolo off" >&2
	exit 1
fi
# LVTS compile-only: objeto compilado nao pode linkar no Image
# nem virar .ko com o simbolo off (compilar != habilitar).
if grep -q " mt6899_lvts_probe\$" "$OUT/System.map"; then
	echo "FAIL Image: LVTS skeleton linkado com simbolo off (fail-open)" >&2
	exit 1
fi
ko_found="$(find "$OUT" -name "mt6899-lvts.ko" -print -quit)" || { echo "FAIL Image: find de 'mt6899-lvts.ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
if [ -n "$ko_found" ]; then
	echo "FAIL Image: mt6899-lvts.ko existe com simbolo off (fail-open)" >&2
	exit 1
# Familia sens-term-chg compile-only: nenhum probe linka no Image
# nem vira .ko (MT6375 =m nao gera .ko sem alvo modules).
for probe in mt6899_scp_probe mt6363_charger_probe \
		rodin_sensors_probe mt6363_probe mt6375_probe; do
	if grep -q " $probe\$" "$OUT/System.map"; then
		echo "FAIL Image: $probe linkado com simbolo off (fail-open)" >&2
		exit 1
	fi
done
for ko in mtk_scp_mt6899.ko mt6363-charger-rodin.ko \
		rodin-mt6899-sensors.ko mt6363-rodin.ko mt6375-rodin.ko \
		rodin-sensorhub.ko rodin-battery-diag.ko; do
	ko_found="$(find "$OUT" -name "$ko" -print -quit)" || { echo "FAIL Image: find de '$ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
	if [ -n "$ko_found" ]; then
		echo "FAIL Image: $ko existe com simbolo off (fail-open)" >&2
		exit 1
	fi
done
# NFC/fingerprint compile-only: objeto compilado nao pode
# linkar no Image nem virar .ko com o simbolo off.
for sym in " mt6899_nfc_probe$" " rodin_fingerprint_probe$"; do
	if grep -q "$sym" "$OUT/System.map"; then
		echo "FAIL Image: $sym linkado com simbolo off (fail-open)" >&2
		exit 1
	fi
done
for ko in "nfc-mt6899-rodin.ko" "rodin-fingerprint.ko"; do
	ko_found="$(find "$OUT" -name "$ko" -print -quit)" || { echo "FAIL Image: find de '$ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
	if [ -n "$ko_found" ]; then
		echo "FAIL Image: $ko existe com simbolo off (fail-open)" >&2
		exit 1
	fi
done
# CCCI compile-only: objeto compilado nao pode linkar no Image
# nem virar .ko com o simbolo off (compilar != habilitar modem).
if grep -q " mtk_ccci_mt6899_probe\$" "$OUT/System.map"; then
	echo "FAIL Image: CCCI skeleton linkado com simbolo off (fail-open)" >&2
	exit 1
fi
ko_found="$(find "$OUT" -name "mtk-ccci-mt6899.ko" -print -quit)" || { echo "FAIL Image: find de 'mtk-ccci-mt6899.ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
if [ -n "$ko_found" ]; then
	echo "FAIL Image: mtk-ccci-mt6899.ko existe com simbolo off (fail-open)" >&2
	exit 1
fi
fi
# Suspend compile-only: objeto nao pode linkar no Image nem
# virar .ko com o simbolo off (compilar != habilitar suspend).
if grep -q " mt6899_suspend_probe\$" "$OUT/System.map"; then
	echo "FAIL Image: suspend skeleton linkado com simbolo off (fail-open)" >&2
	exit 1
fi
ko_found="$(find "$OUT" -name "mt6899-suspend-rodin.ko" -print -quit)" || { echo "FAIL Image: find de 'mt6899-suspend-rodin.ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
if [ -n "$ko_found" ]; then
	echo "FAIL Image: mt6899-suspend-rodin.ko existe com simbolo off (fail-open)" >&2
	exit 1
fi
# UFS/USB skeletons compile-only: objeto compilado nao pode
# linkar no Image nem virar .ko com simbolo off (lane05).
for sym in ufs_mt6899_probe rodin_usb_probe mt6899_xsphy_probe; do
	if grep -q " $sym\$" "$OUT/System.map"; then
		echo "FAIL Image: $sym linkado com simbolo off (fail-open)" >&2
		exit 1
	fi
done
for ko in ufs-mt6899.ko rodin-mt6899-usb.ko phy-mtk-xsphy-mt6899.ko; do
	ko_found="$(find "$OUT" -name "$ko" -print -quit)" || { echo "FAIL Image: find de '$ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
	if [ -n "$ko_found" ]; then
		echo "FAIL Image: $ko existe com simbolo off (fail-open)" >&2
		exit 1
	fi
done
# Touch GT9916R compile-only: fora do Image/.ko, simbolo off.
if grep -q " gt9916r_probe\$" "$OUT/System.map"; then
	echo "FAIL Image: GT9916R linkado com simbolo off" >&2
	exit 1
fi
ko_found="$(find "$OUT" -name "goodix-gt9916r.ko" -print -quit)" || { echo "FAIL Image: find goodix-gt9916r.ko falhou" >&2; exit 1; }
if [ -n "$ko_found" ]; then
	echo "FAIL Image: goodix-gt9916r.ko com simbolo off" >&2
	exit 1
fi
# Audio compile-only: objeto compilado nao pode linkar no
# Image nem virar .ko com SOUND/simbolos off (compilar !=
# habilitar; zero playback/DL0/FS19xx, HW=0).
for sym in mt6899_afe_probe rodin_mt6368_codec_probe \
		rodin_aw882xx_amp_probe; do
	if grep -q " $sym\$" "$OUT/System.map"; then
		echo "FAIL Image: audio $sym linkado com simbolo off" >&2
		exit 1
	fi
done
for ko in mt6899-afe.ko rodin-mt6368-codec.ko \
		rodin-aw882xx-amp.ko rodin-mt6899-mt6363.ko; do
	ko_found="$(find "$OUT" -name "$ko" -print -quit)" || { echo "FAIL Image: find de '$ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
	if [ -n "$ko_found" ]; then
		echo "FAIL Image: $ko existe com simbolo off" >&2
		exit 1
	fi
done
# GPU skeleton compile-only: objeto compilado nao pode linkar no
# Image nem virar .ko com o simbolo off (compilar != habilitar).
if grep -q " rodin_mt6899_gpu" "$OUT/System.map"; then
	echo "FAIL Image: GPU skeleton linkado com simbolo off" >&2
	exit 1
fi
ko_found="$(find "$OUT" -name "rodin_mt6899_gpu.ko" -print -quit)" || { echo "FAIL Image: find de 'rodin_mt6899_gpu.ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
if [ -n "$ko_found" ]; then
	echo "FAIL Image: rodin_mt6899_gpu.ko com simbolo off" >&2
	exit 1
fi
# IOMMU/SMI compile-only: objeto compilado nao pode linkar no
# Image nem virar .ko com o simbolo off (compilar != habilitar).
if grep -q " mtk_iommu_smi_mt6899_probe\$" "$OUT/System.map"; then
	echo "FAIL Image: IOMMU/SMI skeleton linkado com simbolo off (fail-open)" >&2
	exit 1
fi
ko_found="$(find "$OUT" -name "mtk-iommu-smi-mt6899.ko" -print -quit)" || { echo "FAIL Image: find de 'mtk-iommu-smi-mt6899.ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
if [ -n "$ko_found" ]; then
	echo "FAIL Image: mtk-iommu-smi-mt6899.ko existe com simbolo off (fail-open)" >&2
	exit 1
fi
# GPS/connsys compile-only: objetos compilados nao podem
# linkar no Image nem virar .ko com os simbolos off
# (compilar != habilitar combo/GPS, HW=0).
for sym in mtk_connsys_mt6899_probe rodin_nmea_parse \
		rodin_connsys_ownership_check; do
	if grep -q " $sym\$" "$OUT/System.map"; then
		echo "FAIL Image: gps-connsys $sym linkado com simbolo off (fail-open)" >&2
		exit 1
	fi
done
for ko in mtk-connsys-mt6899.ko rodin-connsys-nmea.ko; do
	ko_found="$(find "$OUT" -name "$ko" -print -quit)" || { echo "FAIL Image: find de '$ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
	if [ -n "$ko_found" ]; then
		echo "FAIL Image: $ko existe com simbolo off (fail-open)" >&2
		exit 1
	fi
done
# Lane9 wifi-bt/GNSS compile-only: objetos compilados nao podem
# linkar no Image nem virar .ko com os simbolos off (wifi-bt nao
# tinha negativo pos-Image; compilar != habilitar combo, HW=0).
for sym in mtk_wifi_bt_mt6899_data_valid mtk_wifi_mt6899_data \
	mtk_bt_mt6899_data rodin_gps_gate_check; do
	if grep -q " $sym\$" "$OUT/System.map"; then
		echo "FAIL Image: lane9 $sym linkado com simbolo off (fail-open)" >&2
		exit 1
	fi
done
for ko in mtk-wifi-bt-mt6899.ko rodin_connsys_wifi_bt.ko \
	rodin_gnss.ko; do
	ko_found="$(find "$OUT" -name "$ko" -print -quit)" || { echo "FAIL Image: find de '$ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
	if [ -n "$ko_found" ]; then
		echo "FAIL Image: $ko existe com simbolo off (fail-open)" >&2
		exit 1
	fi
done
# WDT/GPS gate compile-only (B1-05/B2-08): probe static, a
# guarda e o .ko ausente (System.map nao prova static).
for ko in mtk-wdt-mt6899-rodin.ko rodin-gps-gate.ko \
		rodin-gps-driver.ko; do
	ko_found="$(find "$OUT" -name "$ko" -print -quit)" || { echo "FAIL Image: find de '$ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
	if [ -n "$ko_found" ]; then
		echo "FAIL Image: $ko existe com simbolo off (fail-open)" >&2
		exit 1
	fi
done
for ko in clk-mt6899.ko clk-mt6899-apmixedsys.ko clk-mt6899-mmsys.ko pinctrl-mt6899.ko mtk_dsi_mt6899.ko mtk-eint-mt6899.ko mtk-sd.ko; do
	ko_found="$(find "$OUT" -name "$ko" -print -quit)" || { echo "FAIL Image: find de '$ko' falhou (ausencia de .ko nao provada)" >&2; exit 1; }
	if [ -n "$ko_found" ]; then
		echo "FAIL Image: $ko existe, driver tinha que ser built-in" >&2
		exit 1
	fi
done
echo "Image OK: $(stat -c%s "$IMAGE") bytes, clk/pinctrl built-in"

# checkpatch em TODOS os mt6899*.dts/.dtsi, nao so no .dts: fragmento
# novo com warning nao pode passar despercebido (ran=0 = FAIL).
ran=0
for f in "$ROOT"/arch/arm64/boot/dts/mediatek/mt6899*.dts*; do
	test -s "$f" || { echo "FAIL checkpatch: $f ausente/vazio" >&2; exit 1; }
	perl "$TREE/scripts/checkpatch.pl" --no-tree --strict -f "$f"
	ran=$((ran + 1))
done
if [ "$ran" -eq 0 ]; then echo "FAIL checkpatch: nenhum DTS conferido" >&2; exit 1; fi
echo "checkpatch DTS OK: $ran arquivos"
# Lista em array (sem continuacao \\ por linha): backslash esquecido
# ja cortou a lista em sensors.c/amp.c -- 6 arquivos (sound/cpufreq/mfd)
# escaparam do checkpatch e o shell tentou executar o .c seguinte como
# comando (set -e derrubava o mini-build apos Image OK, sem MINI_BUILD_OK).
# Array dispensa continuacao; contagem exata e ratchet fail-closed:
# arquivo novo/removido exige atualizar o numero conscientemente.
# Sem duplicata: 9 nomeados ja estavam em latent_c (focal/
# dsi/phy/aw21024/lvts/scp/charger/sensors) -- ratchet
# 46 contava 36 unicos e 15 headers latentes escapavam do --strict.
# latent_all (.c+.h) + nomeados nao-latentes + headers dos nomeados
# + machine audio mt6363 (.c escapava). Unico == total, senao FAIL.
checkpatch_files=(
	"$ROOT/drivers/clk/mediatek/clk-mt6899.c"
	"$ROOT/drivers/clk/mediatek/clk-mt6899-apmixedsys.c"
	"$ROOT/drivers/clk/mediatek/clk-mt6899-mmsys.c"
	"$ROOT/drivers/pinctrl/mediatek/pinctrl-mt6899.c"
	"$ROOT/drivers/pinctrl/mediatek/pinctrl-mt6899.h"
	"$ROOT/drivers/pinctrl/mediatek/mtk-eint-mt6899.c"
	"$ROOT/drivers/pinctrl/mediatek/mtk-eint-mt6899.h"
	"${latent_all[@]}"
	"$ROOT/drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c"
	"$ROOT/drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.h"
	"$ROOT/drivers/gnss/rodin-connsys-nmea.c"
	"$ROOT/drivers/gnss/rodin-connsys-nmea.h"
	"$ROOT/sound/soc/mediatek/mt6899/mt6899-afe.c"
	"$ROOT/sound/soc/mediatek/mt6899/mt6899-afe.h"
	"$ROOT/sound/soc/mediatek/mt6899/rodin-mt6368-codec.c"
	"$ROOT/sound/soc/mediatek/mt6899/rodin-aw882xx-amp.c"
	"$ROOT/sound/soc/mediatek/mt6899/rodin-mt6368-aw882xx.h"
	"$ROOT/sound/soc/mediatek/mt6899/rodin-mt6899-mt6363.c"
	"$ROOT/sound/soc/mediatek/mt6899/rodin-mt6899-mt6363.h"
	"$ROOT/drivers/cpufreq/mediatek-cpufreq-hw.c"
	"$ROOT/drivers/mfd/mt6363-rodin.c"
	"$ROOT/drivers/mfd/mt6363-rodin.h"
	"$ROOT/drivers/mfd/mt6375-rodin.c"
	"$ROOT/drivers/mfd/mt6375-rodin.h"
	"$ROOT/drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c"
)
checkpatch_esperado=76 # lane9: 24 nomeados + 52 latentes .c+.h (wifi-bt rodin + gnss)
if [ "${#checkpatch_files[@]}" -ne "$checkpatch_esperado" ]; then
	echo "FAIL checkpatch: esperado $checkpatch_esperado arquivos, veio ${#checkpatch_files[@]}" >&2; exit 1
fi
unicos="$(printf '%s\n' "${checkpatch_files[@]}" | sort -u | wc -l)"
if [ "$unicos" -ne "${#checkpatch_files[@]}" ]; then
	echo "FAIL checkpatch: duplicata na lista ($unicos unicos de ${#checkpatch_files[@]}; ratchet inflado)" >&2; exit 1
fi
for f in "${checkpatch_files[@]}"; do
	test -s "$f" || { echo "FAIL checkpatch: $f ausente/vazio" >&2; exit 1; }
done
perl "$TREE/scripts/checkpatch.pl" --no-tree --strict -f "${checkpatch_files[@]}"
echo "checkpatch OK: mt6899*.dts* + drivers MT6899 + latentes"
echo "MINI_BUILD_OK NAO-FLASHABLE HW=0"
