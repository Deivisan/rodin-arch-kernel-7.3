#!/bin/sh
# Fail closed: every MT6899 audio node in the compiled rodin DTB
# must be status = "disabled", individually -- counting "okay"
# nodes is not enough (a uart0<->afe swap would still count 1).
# NAO-FLASHABLE, HW=0: ZERO DL0/FS19xx playback; passing this
# check authorises no playback/capture/flash/reboot/UFS access.
#
# Usage: scripts/check-rodin-audio-afe-disabled.sh <mt6899-rodin.dtb>
# Missing tools, nodes or properties are failures, never skips.
set -eu

dtb=${1:?usage: check-rodin-audio-afe-disabled.sh <dtb>}
[ -f "$dtb" ] || { echo "FAIL: no such dtb: $dtb" >&2; exit 1; }
command -v fdtget >/dev/null 2>&1 || {
	echo "FAIL: fdtget not found, cannot prove audio disabled" >&2
	exit 1
}
command -v fdtdump >/dev/null 2>&1 || {
	echo "FAIL: fdtdump not found, cannot prove no dai-link/DL0" >&2
	exit 1
}

for path in \
	/soc/mt6899-afe-pcm@11050000/syscon@11050000 \
	/soc/mt6899-afe-pcm@11050000 \
	/soc/audio-sram@11060000 \
	/soc/mtk-btcvsd-snd@18830000 \
	/sound \
	/snd-audio-dsp
do
	st=$(fdtget "$dtb" "$path" status) || {
		echo "FAIL: $path missing or has no status" >&2
		exit 1
	}
	echo "$path status=$st"
	[ "$st" = "disabled" ] || {
		echo "FAIL: $path is $st, want disabled" >&2
		exit 1
	}
done

# No playback surface may exist in the blob at all, even under a
# disabled parent: no dai-link, DL0, FS19xx amp or IPIC node/prop.
# Capture first: in POSIX sh (no pipefail) a failing fdtdump in a
# pipe is masked by grep finding nothing -- fail open.  Same
# pattern as check-rodin-storage-disabled.sh.
dump=$(fdtdump "$dtb") || {
	echo "FAIL: fdtdump failed, cannot prove no dai-link/DL0" >&2
	exit 1
}
[ -n "$dump" ] || { echo "FAIL: empty fdtdump for $dtb" >&2; exit 1; }
if printf '%s\n' "$dump" | grep -qiE 'dai-link|dailink|dl0|fs19|ipic|playback|downlink'; then
	echo "FAIL: dai-link/DL0/FS19xx/IPIC/playback present in DTB" >&2
	exit 1
fi

echo "verify OK: all 6 audio nodes disabled (afe_clk, afe, audio-sram, btcvsd, sound, snd-audio-dsp), zero dai-link/DL0/FS19xx/IPIC"
