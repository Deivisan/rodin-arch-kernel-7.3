#!/bin/sh
# Fail-closed check for the rodin pinmux groups.  NAO-FLASHABLE.
#
# Usage: scripts/check-rodin-pinmux-disabled.sh <mt6899-rodin.dtb>
#
# Passes only if, in the compiled DTB:
#   - /soc/pinctrl@10005000 is status = "disabled";
#   - every expected pinmux group exists under it with a non-empty
#     pinmux property;
#   - no node anywhere references a group via any pinctrl-<n> state
#     (pinctrl-0, pinctrl-1, ...; groups are inert descriptions
#     until the pinctrl driver is ported).
# Missing tools, nodes or properties are failures, never skips.
set -eu

dtb=${1:?usage: check-rodin-pinmux-disabled.sh <dtb>}
[ -f "$dtb" ] || { echo "FAIL: no such dtb: $dtb" >&2; exit 1; }
command -v fdtget >/dev/null 2>&1 || { echo "FAIL: fdtget not found" >&2; exit 1; }
command -v fdtdump >/dev/null 2>&1 || { echo "FAIL: fdtdump not found" >&2; exit 1; }

pio=/soc/pinctrl@10005000
st=$(fdtget "$dtb" "$pio" status) || { echo "FAIL: $pio status unreadable" >&2; exit 1; }
[ "$st" = "disabled" ] || { echo "FAIL: $pio status=$st, want disabled" >&2; exit 1; }
echo "$pio status=disabled"

groups="uart0-pins i2c0-pins i2c3-pins i2c5-pins i2c6-pins i2c11-pins
spi1-touch-pins touch-gpio-pins display-gpio-pins spi2-fingerprint-pins
fingerprint-gpio-pins spi3-ese-pins nfc-gpio-pins msdc2-pins"
for g in $groups; do
	vals=$(fdtget -t x "$dtb" "$pio/$g" pinmux) \
		|| { echo "FAIL: group $g missing pinmux" >&2; exit 1; }
	[ -n "$vals" ] || { echo "FAIL: group $g empty pinmux" >&2; exit 1; }
	echo "$g pinmux=[$vals]"
done

# Capture first: in POSIX sh (no pipefail) a failing fdtdump in a
# pipe is masked by grep finding nothing -- fail open.  Same
# pattern as check-rodin-storage-disabled.sh.
dump=$(fdtdump "$dtb") || { echo "FAIL: fdtdump failed on $dtb" >&2; exit 1; }
[ -n "$dump" ] || { echo "FAIL: empty fdtdump for $dtb" >&2; exit 1; }
if printf '%s\n' "$dump" | grep -Eq 'pinctrl-[0-9]+[[:space:]]*='; then
	echo "FAIL: a node references a pinmux group via pinctrl-<n>" >&2
	exit 1
fi
echo "verify OK: pinmux groups present, pio disabled, no pinctrl-<n> consumer"
