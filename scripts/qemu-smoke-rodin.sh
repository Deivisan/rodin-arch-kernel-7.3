#!/usr/bin/env bash
# qemu-smoke-rodin.sh — smoke QEMU do kernel 7.3 rodin (MT6899), <=60s, fail-closed.
# NAO-FLASHABLE: roda só em emulador (machine virt), nunca toca hardware/UFS.
#
# Uso:
#   scripts/qemu-smoke-rodin.sh <Image> <dtb> [initramfs]
#   scripts/qemu-smoke-rodin.sh --virt <Image> [initramfs]
#     --virt: sem -dtb; QEMU gera o DTB da machine virt (PL011/GIC virt).
#     Prova a Image; NAO prova o DTB rodin (console/GIC MT6899 nao existem
#     na virt: earlycon mtk8250 some e gic_of_init aborta -- medido 2026-12-26).
#   QEMU_SMOKE_TIMEOUT=30 scripts/qemu-smoke-rodin.sh <Image> <dtb>
#   scripts/qemu-smoke-rodin.sh --self-test   # negativos, sem QEMU/kernel real
#
# PASS (rc=0) somente se TODOS:
#   - Image existe, não-vazia, magic arm64 (ARM\x64 em offset 56)
#   - dtb existe, não-vazio, magic DTB (d00dfeed)
#   - qemu-system-aarch64 presente; timeout inteiro 1..60 (rejeita >60/0/negativo/texto)
#   - log contém "Linux version" E marcador de boot tardio
#     ("Run /init", "Freeing unused kernel", ou panic VFS sem rootfs = chegou ao VFS)
#   - sem panic precoce (antes de "Freeing unused kernel"/VFS) e sem timeout sem marcador
# Qualquer dúvida = FAIL rc!=0. Nunca "|| true".
set -u

MAX_TIMEOUT=60
TIMEOUT_S="${QEMU_SMOKE_TIMEOUT:-45}"
QEMU_BIN="${QEMU_BIN:-qemu-system-aarch64}"
MEM_MB="${QEMU_SMOKE_MEM_MB:-1024}"
LOG_FILE="${QEMU_SMOKE_LOG:-}"

fail() { echo "QEMU_SMOKE_FAIL: $*" >&2; exit 1; }

check_timeout() {
    case "$TIMEOUT_S" in
        ''|*[!0-9]*) fail "timeout inválido (inteiro 1..$MAX_TIMEOUT): '$TIMEOUT_S'" ;;
    esac
    # rejeita zeros à esquerda ambíguos e faixa fora do teto de 1min
    [ "$TIMEOUT_S" -ge 1 ] 2>/dev/null || fail "timeout < 1: $TIMEOUT_S"
    [ "$TIMEOUT_S" -le "$MAX_TIMEOUT" ] || fail "timeout $TIMEOUT_S > ${MAX_TIMEOUT}s (teto smoke 1min)"
    case "$MEM_MB" in
        ''|*[!0-9]*) fail "memória inválida: '$MEM_MB'" ;;
    esac
    [ "$MEM_MB" -ge 256 ] && [ "$MEM_MB" -le 4096 ] || fail "memória fora de 256..4096 MB: $MEM_MB"
}

# magic check via od (POSIX), sem executar o arquivo conferido
hex_at() { # file offset count
    od -An -tx1 -j "$2" -N "$3" -- "$1" 2>/dev/null | tr -d ' \n'
}

check_image() {
    local f="$1"
    [ -n "$f" ] || fail "Image não informada"
    [ -f "$f" ] || fail "Image inexistente: $f"
    [ -s "$f" ] || fail "Image vazia: $f"
    # arm64 Image header: magic 0x644d5241 ("ARM\x64" LE) em offset 56
    local magic; magic="$(hex_at "$f" 56 4)"
    [ "$magic" = "41524d64" ] || fail "Image sem magic arm64 (offset56=$magic, esperado 41524d64): $f"
}

check_dtb() {
    local f="$1"
    [ -n "$f" ] || fail "dtb não informado"
    [ -f "$f" ] || fail "dtb inexistente: $f"
    [ -s "$f" ] || fail "dtb vazio: $f"
    local magic; magic="$(hex_at "$f" 0 4)"
    [ "$magic" = "d00dfeed" ] || fail "dtb sem magic d00dfeed (=$magic): $f"
}

verdict() { # logfile qemu_rc
    local log="$1" rc="$2"
    [ -s "$log" ] || fail "log QEMU vazio (rc=$rc)"
    grep -q "Linux version" "$log" || fail "sem 'Linux version' no log (rc=$rc) — kernel não arrancou"
    if grep -qE "Run /init|Freeing unused kernel" "$log"; then
        echo "QEMU_SMOKE_OK: kernel 7.3 bootou até init/userspace (rc=$rc)"
        return 0
    fi
    if grep -q "VFS: Unable to mount root fs" "$log"; then
        # sem rootfs/initramfs isto é o fim esperado: prova boot até VFS
        echo "QEMU_SMOKE_OK: kernel 7.3 bootou até VFS (panic sem rootfs é esperado no smoke, rc=$rc)"
        return 0
    fi
    if grep -q "gic_of_init" "$log" && grep -q "synchronous external abort" "$log"; then
        fail "abort em gic_of_init: DTB descreve GIC fora da machine virt (esperado p/ DTB rodin na virt; use --virt p/ provar a Image, rc=$rc)"
    fi
    if grep -q "Kernel panic" "$log"; then
        fail "panic precoce sem marcador de boot tardio (rc=$rc)"
    fi
    fail "sem marcador de boot tardio em ${TIMEOUT_S}s (rc=$rc; 124=timeout)"
}

run_smoke() {
    local image="${1:-}" dtb="${2:-}" initrd="${3:-}"
    [ $# -le 3 ] || fail "args demais (máx Image dtb [initramfs])"
    check_timeout
    check_image "$image"
    [ "$dtb" = "--virt" ] || check_dtb "$dtb"
    if [ -n "$initrd" ]; then
        [ -f "$initrd" ] && [ -s "$initrd" ] || fail "initramfs inexistente/vazio: $initrd"
    fi
    command -v "$QEMU_BIN" >/dev/null 2>&1 || fail "qemu não encontrado: $QEMU_BIN"
    command -v timeout >/dev/null 2>&1 || fail "coreutils timeout não encontrado"

    local log cleanup=0
    if [ -n "$LOG_FILE" ]; then log="$LOG_FILE"; else
        log="$(mktemp "${TMPDIR:-/tmp}/qemu-smoke-rodin.XXXXXX.log")" || fail "mktemp falhou"
        cleanup=1
    fi
    # append explícito: console serial, sem rede/disco/host — nada de flash/UFS
    # earlycon explicito no PL011 da virt (0x09000000): earlycon pelado segue
    # o stdout-path do DTB (mtk8250 no rodin) e o log sai vazio na virt.
    local -a args=(
        -machine virt -cpu cortex-a57 -m "$MEM_MB" -no-reboot
        -kernel "$image"
        -append "earlycon=pl011,0x09000000 console=ttyAMA0 keep_bootcon panic=-1 loglevel=8"
        -serial "file:$log" -monitor none -display none -nic none
    )
    [ "$dtb" = "--virt" ] || args+=(-dtb "$dtb")
    [ -n "$initrd" ] && args+=(-initrd "$initrd")

    local start end rc
    start="$(date +%s)"
    timeout --signal=TERM --kill-after=5 "${TIMEOUT_S}s" "$QEMU_BIN" "${args[@]}" >/dev/null 2>&1
    rc=$?
    end="$(date +%s)"
    echo "qemu rc=$rc elapsed=$((end-start))s timeout=${TIMEOUT_S}s log=$log"
    verdict "$log" "$rc"
    local vrc=$?
    [ "$cleanup" = 1 ] && rm -f "$log"
    return $vrc
}

self_test() {
    local d; d="$(mktemp -d)" || fail "mktemp -d falhou"
    trap "rm -rf '$d'" EXIT
    # fixtures mínimas com magic correto (não são kernel real)
    python3 - "$d" <<'PY' || fail "gerar fixtures falhou"
import sys, os
d = sys.argv[1]
img = bytearray(4096); img[56:60] = b"ARM\x64"
open(os.path.join(d, "Image"), "wb").write(img)
dtb = bytearray(1024); dtb[0:4] = bytes.fromhex("d00dfeed")
open(os.path.join(d, "rodin.dtb"), "wb").write(dtb)
open(os.path.join(d, "bad.dtb"), "wb").write(b"\x00" * 1024)
open(os.path.join(d, "empty"), "wb").close()
PY
    local fails=0
    expect_fail() { # nome, comando...
        local name="$1"; shift
        if "$@" >/dev/null 2>&1; then echo "SELFTEST_FAIL: $name devia falhar e passou" >&2; fails=$((fails+1));
        else echo "selftest ok (rejeitou): $name"; fi
    }
    expect_fail "sem args"            bash "$0"
    expect_fail "image inexistente"   bash "$0" "$d/nope" "$d/rodin.dtb"
    expect_fail "image vazia"         bash "$0" "$d/empty" "$d/rodin.dtb"
    expect_fail "dtb magic errado"    bash "$0" "$d/Image" "$d/bad.dtb"
    expect_fail "args demais"         bash "$0" "$d/Image" "$d/rodin.dtb" x y
    expect_fail "timeout 61"          env QEMU_SMOKE_TIMEOUT=61 bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_fail "timeout 0"           env QEMU_SMOKE_TIMEOUT=0 bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_fail "timeout texto"       env QEMU_SMOKE_TIMEOUT=false bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_fail "timeout negativo"    env QEMU_SMOKE_TIMEOUT=-5 bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_fail "qemu ausente"        env QEMU_BIN=/nonexistent/qemu bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_fail "--virt sem image"    bash "$0" --virt
    [ "$fails" = 0 ] || fail "self-test: $fails negativos não rejeitados"
    echo "QEMU_SMOKE_SELFTEST_OK: 11/11 negativos rejeitados (fail-closed)"
}

case "${1:-}" in
    --self-test) self_test ;;
    --virt) [ $# -le 3 ] || fail "args demais (máx --virt Image [initramfs])"; run_smoke "${2:-}" "--virt" "${3:-}" ;;
    -h|--help) sed -n '2,20p' "$0" ;;
    *) run_smoke "$@" ;;
esac
