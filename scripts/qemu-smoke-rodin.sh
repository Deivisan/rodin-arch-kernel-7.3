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
#   - log contém "Linux version" E marcador de boot tardio ANTES de qualquer
#     panic ("Run /init"/"Freeing unused kernel"; sem initramfs, panic VFS
#     sem rootfs = chegou ao VFS). Com initramfs, só "Run /init" prova PASS.
#   - --virt é mais estrito (prova da Image): PASS só com "Run /init" depois
#     de "Linux version" (+ RODIN_INITRAMFS_OK depois, com initramfs),
#     ZERO "Kernel panic" no log (panic VFS = FAIL, não é prova) e rc=0 do
#     QEMU (timeout/hang depois do marcador = FAIL; /init tem que desligar,
#     ex. make-initramfs-min.sh). "Freeing unused kernel" sozinho não passa.
#   - abort em gic_of_init é FAIL sempre, mesmo com marcador depois no log
#   - QEMU_SMOKE_LOG é removido antes da rodada e conferido ausente:
#     log stale nunca vira PASS. Log que é a própria Image/dtb/initramfs,
#     diretório, device/FIFO ou em diretório inexistente = FAIL sem apagar
#     nada (symlink stale sai, o alvo fica intacto).
#   - teto de parede 60s INCLUI o kill-after=5 (timeout=60 roda 55+5)
#   - marcador antes de "Linux version 7.3" = log stale/concatenado FAIL;
#     com initramfs (qualquer modo) panic em qualquer ponto e rc!=0 FAIL
#   - QEMU_BIN tem que responder --version como QEMU (stub/true = FAIL)
# Qualquer dúvida = FAIL rc!=0. Nunca mascarar rc.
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
    # faixa fora do teto de 1min (zeros à esquerda são decimal p/ test/timeout)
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

verdict() { # logfile qemu_rc has_initrd(0|1) is_virt(0|1) -- 1 em FAIL, nunca exit
    local log="$1" rc="$2" has_initrd="${3:-0}" is_virt="${4:-0}"
    vfail() { echo "QEMU_SMOKE_FAIL: $*" >&2; return 1; }
    [ -s "$log" ] || { vfail "log QEMU vazio (rc=$rc)"; return 1; }
    case "$rc" in 126|127) vfail "QEMU nao executou (rc=$rc: 126/127 do timeout)"; return 1;; esac
    local linux_l
    linux_l="$(grep -a -n -m1 -E '^(\[[^]]*\] ?)*Linux version 7\.3([. ]|$)' "$log" | cut -d: -f1)"
    [ -n "$linux_l" ] || { vfail "sem 'Linux version 7.3' ancorado no log (rc=$rc) — kernel não arrancou ou versao errada"; return 1; }
    # abort de GIC é incompatibilidade DTB x machine: FAIL mesmo se um
    # marcador tardio aparecer depois no mesmo log (ordem importa).
    if grep -a -q "gic_of_init" "$log" && grep -a -q "synchronous external abort" "$log"; then
        vfail "abort em gic_of_init: DTB descreve GIC fora da machine virt (esperado p/ DTB rodin na virt; use --virt p/ provar a Image, rc=$rc)"; return 1
    fi
    local init_l free_l vfs_l panic_l marker_l=0
    init_l="$(grep -a -n -m1 "Run /init" "$log" | cut -d: -f1)"
    free_l="$(grep -a -n -m1 "Freeing unused kernel" "$log" | cut -d: -f1)"
    vfs_l="$(grep -a -n -m1 "VFS: Unable to mount root fs" "$log" | cut -d: -f1)"
    panic_l="$(grep -a -n -m1 "Kernel panic" "$log" | cut -d: -f1)"
    if [ "$is_virt" = 1 ]; then
        # --virt prova a Image até userspace: panic VFS (sem rootfs) NÃO
        # é PASS aqui -- sem initramfs/rootfs que rode /init, é FAIL.
        # Qualquer panic, antes ou depois do marcador, reprova; e o QEMU
        # tem que sair rc=0 (poweroff do /init), timeout = hang = FAIL.
        if [ -n "$panic_l" ]; then
            if [ -n "$vfs_l" ]; then
                vfail "--virt: panic VFS sem rootfs (linha $panic_l) não prova boot até /init; passe initramfs (rc=$rc)"; return 1
            fi
            vfail "--virt: Kernel panic (linha $panic_l) reprova o smoke (rc=$rc)"; return 1
        fi
        [ -n "$init_l" ] || { vfail "--virt: sem 'Run /init' no log (Freeing/VFS não provam userspace, rc=$rc)"; return 1; }
        [ "$init_l" -gt "$linux_l" ] || { vfail "--virt: 'Run /init' (linha $init_l) antes de 'Linux version' (linha $linux_l): log concatenado/stale (rc=$rc)"; return 1; }
        if [ "$has_initrd" = 1 ]; then
            local ok_l; ok_l="$(grep -a -n -m1 "RODIN_INITRAMFS_OK" "$log" | cut -d: -f1)"
            [ -n "$ok_l" ] && [ "$ok_l" -gt "$init_l" ] || { vfail "--virt: Run /init sem RODIN_INITRAMFS_OK posterior: /init nao executou (rc=$rc)"; return 1; }
        fi
        [ "$rc" = 0 ] || { vfail "--virt: QEMU rc=$rc != 0 (124=timeout/hang após marcador; /init tem que desligar)"; return 1; }
        echo "QEMU_SMOKE_OK: kernel 7.3 --virt bootou até Run /init sem panic (rc=$rc)"
        return 0
    fi
    if [ "$has_initrd" = 1 ]; then
        # com initramfs pedido, VFS/Freeing nao provam o initramfs:
        # exige Run /init E RODIN_INITRAMFS_OK depois dele (orch5,
        # provado em QEMU real --virt; /init do make-initramfs-min.sh)
        [ -n "$init_l" ] || { vfail "initramfs informado mas sem 'Run /init' no log (rc=$rc)"; return 1; }
        [ "$init_l" -gt "$linux_l" ] || { vfail "'Run /init' (linha $init_l) antes de 'Linux version' (linha $linux_l): log concatenado/stale (rc=$rc)"; return 1; }
        [ "$rc" = 0 ] || { vfail "initramfs: QEMU rc=$rc != 0 (124=timeout/hang apos marcador; /init tem que desligar)"; return 1; }
        [ -n "$panic_l" ] && { vfail "initramfs: Kernel panic (linha $panic_l) reprova mesmo apos marcador (rc=$rc)"; return 1; }
        local ok_l; ok_l="$(grep -a -n -m1 "RODIN_INITRAMFS_OK" "$log" | cut -d: -f1)"
        [ -n "$ok_l" ] && [ "$ok_l" -gt "$init_l" ] || { vfail "Run /init sem RODIN_INITRAMFS_OK posterior: /init nao executou (rc=$rc)"; return 1; }
        marker_l="$init_l"
    elif [ -n "$init_l" ] || [ -n "$free_l" ]; then
        marker_l="${init_l:-$free_l}"
        [ -n "$init_l" ] && [ -n "$free_l" ] && [ "$free_l" -lt "$marker_l" ] && marker_l="$free_l"
    elif [ -n "$vfs_l" ]; then
        [ "$vfs_l" -gt "$linux_l" ] || { vfail "marcador VFS (linha $vfs_l) antes de 'Linux version' (linha $linux_l): log concatenado/stale (rc=$rc)"; return 1; }
        if [ -n "$panic_l" ] && [ "$panic_l" -lt "$vfs_l" ]; then
            vfail "panic precoce (linha $panic_l) antes do marcador VFS (linha $vfs_l, rc=$rc)"; return 1
        fi
        echo "QEMU_SMOKE_OK: kernel 7.3 bootou até VFS (panic sem rootfs é esperado no smoke, rc=$rc)"
        return 0
    fi
    if [ "$marker_l" -gt 0 ]; then
        [ "$marker_l" -gt "$linux_l" ] || { vfail "marcador (linha $marker_l) antes de 'Linux version' (linha $linux_l): log concatenado/stale (rc=$rc)"; return 1; }
        if [ -n "$panic_l" ] && [ "$panic_l" -lt "$marker_l" ]; then
            vfail "panic precoce (linha $panic_l) antes do marcador de boot tardio (linha $marker_l, rc=$rc)"; return 1
        fi
        # panic depois do marcador so e o VFS-sem-rootfs esperado
        # (Freeing -> VFS -> panic); outro panic tardio reprova.
        if [ -n "$panic_l" ] && ! { [ -n "$vfs_l" ] && [ "$vfs_l" -ge "$marker_l" ] && [ "$panic_l" -ge "$vfs_l" ]; }; then
            vfail "panic tardio (linha $panic_l) apos marcador (linha $marker_l) sem VFS-sem-rootfs (rc=$rc)"; return 1
        fi
        echo "QEMU_SMOKE_OK: kernel 7.3 bootou até init/userspace (rc=$rc)"
        return 0
    fi
    if [ -n "$panic_l" ]; then
        vfail "panic precoce sem marcador de boot tardio (rc=$rc)"; return 1
    fi
    vfail "sem marcador de boot tardio em ${TIMEOUT_S}s (rc=$rc; 124=timeout)"; return 1
}

run_smoke() {
    local image="${1:-}" dtb="${2:-}" initrd="${3:-}"
    [ $# -le 3 ] || fail "args demais (máx Image dtb [initramfs])"
    check_timeout
    check_image "$image"
    [ "$dtb" = "--virt" ] || check_dtb "$dtb"
    if [ -n "$initrd" ]; then
        [ -f "$initrd" ] && [ -s "$initrd" ] || fail "initramfs inexistente/vazio: $initrd"
        local imagic; imagic="$(hex_at "$initrd" 0 6)"
        case "$imagic" in
            1f8b*|303730373031|fd377a585a00) ;; # gzip | cpio newc | xz
            *) fail "initramfs sem magic gzip/cpio-newc/xz (=$imagic): $initrd" ;;
        esac
    fi
    command -v "$QEMU_BIN" >/dev/null 2>&1 || fail "qemu não encontrado: $QEMU_BIN"
    command -v timeout >/dev/null 2>&1 || fail "coreutils timeout não encontrado"
    # sem pipe p/ head: rc do --version nao pode ser mascarado (binario que
    # imprime a linha e sai rc!=0, ou pendura, nao e QEMU provado)
    qemu_ver="$(timeout 5 "$QEMU_BIN" --version 2>/dev/null)" \
        || fail "QEMU_BIN --version falhou ou estourou 5s: $QEMU_BIN"
    qemu_ver="${qemu_ver%%$'\n'*}"
    case "$qemu_ver" in
        "QEMU emulator version "*) ;;
        *) fail "QEMU_BIN nao e QEMU real (--version='$qemu_ver'): $QEMU_BIN" ;;
    esac

    local log cleanup=0
    if [ -n "$LOG_FILE" ]; then
        log="$LOG_FILE"
        case "$log" in *,*) fail "QEMU_SMOKE_LOG com virgula injeta opcao no -serial file:: $log";; esac
        [ -d "$log" ] && fail "QEMU_SMOKE_LOG é diretório: $log"
        # log nunca pode ser um insumo: rm abaixo apagaria a Image/dtb/
        # initramfs conferidos e o veredito leria o insumo como log.
        local input
        for input in "$image" "$dtb" "$initrd"; do
            [ -n "$input" ] && [ "$input" != "--virt" ] || continue
            if [ "$log" = "$input" ] || { [ -e "$log" ] && [ "$log" -ef "$input" ]; }; then
                fail "QEMU_SMOKE_LOG é o próprio insumo ($input): recusado sem apagar nada"
            fi
        done
        # device/FIFO/socket existente não é log descartável: recusar
        # ANTES do rm (ex. /dev/null). Symlink stale é ok: sai o link.
        if [ -e "$log" ] && [ ! -f "$log" ] && [ ! -L "$log" ]; then
            fail "QEMU_SMOKE_LOG existe e não é arquivo regular nem symlink: $log"
        fi
        case "$log" in
            */*)
                local log_dir="${log%/*}"; [ -n "$log_dir" ] || log_dir="/"
                [ -d "$log_dir" ] || fail "diretório do QEMU_SMOKE_LOG inexistente: $log_dir" ;;
        esac
        # nunca ler log de rodada anterior: remove antes (symlink sai, alvo fica)
        rm -f -- "$log" || fail "não consegui remover log anterior: $log"
        # prova de frescor determinística: depois do rm o caminho tem que
        # estar ausente; o que o veredito ler foi criado nesta rodada.
        if [ -e "$log" ] || [ -L "$log" ]; then
            fail "log stale não removido, recusando ler: $log"
        fi
    else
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

    # teto de parede <=60s inclui o kill-after: timeout=60 roda 55s
    # + 5s de graca (antes: 60+5=65s furava o teto do smoke).
    local run_s="$TIMEOUT_S"
    [ "$run_s" -gt 55 ] && run_s=55
    local start end rc
    start="$(date +%s)"
    timeout --signal=TERM --kill-after=5 "${run_s}s" "$QEMU_BIN" "${args[@]}" >/dev/null 2>&1
    rc=$?
    end="$(date +%s)"
    echo "qemu rc=$rc elapsed=$((end-start))s timeout=${TIMEOUT_S}s run=${run_s}s kill-after=5s log=$log"
    [ $((end-start)) -le 62 ] || fail "smoke estourou teto de parede: $((end-start))s > 60s+folga"
    local has_initrd=0 is_virt=0
    [ -n "$initrd" ] && has_initrd=1
    [ "$dtb" = "--virt" ] && is_virt=1
    if verdict "$log" "$rc" "$has_initrd" "$is_virt"; then
        [ "$cleanup" = 1 ] && rm -f "$log"
        return 0
    fi
    [ "$cleanup" = 1 ] && echo "log retido p/ diagnóstico: $log" >&2
    return 1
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
open(os.path.join(d, "badimg"), "wb").write(b"\x00" * 4096)
open(os.path.join(d, "initrd"), "wb").write(b"070701" + b"0" * 104)
open(os.path.join(d, "badinitrd"), "wb").write(b"garbage-not-cpio")
open(os.path.join(d, "empty"), "wb").close()
stub = os.path.join(d, "qemu-stub")
open(stub, "w").write('''#!/usr/bin/env bash
[ "${1:-}" = --version ] && { echo "QEMU emulator version 9.0.0 (stub self-test)"; exit 0; }
log=""; prev=""
for a in "$@"; do case "$prev" in -serial) log="${a#file:}";; esac; prev="$a"; done
[ -n "${STUB_ARGS:-}" ] && printf '%s\\n' "$@" > "$STUB_ARGS"
if [ "${STUB_WRITE:-1}" = 1 ]; then printf '%s\\n' "$STUB_LINES" > "$log"; [ "${STUB_BINARY:-0}" = 1 ] && printf '\\000\\001lixo-binario\\n' >> "$log"; fi
exit "${STUB_RC:-0}"
''')
os.chmod(stub, 0o755)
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
    expect_fail "image magic errado"  bash "$0" "$d/badimg" "$d/rodin.dtb"
    expect_fail "dtb inexistente"     bash "$0" "$d/Image" "$d/nope.dtb"
    expect_fail "dtb vazio"           bash "$0" "$d/Image" "$d/empty"
    expect_fail "initramfs ausente"   bash "$0" "$d/Image" "$d/rodin.dtb" "$d/nope"
    expect_fail "mem 0"               env QEMU_SMOKE_MEM_MB=0 bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_fail "mem texto"           env QEMU_SMOKE_MEM_MB=texto bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_fail "--virt args demais"  bash "$0" --virt "$d/Image" a b
    expect_fail "--self-test extra"   bash "$0" --self-test lixo
    # negativos de veredito (stub escreve o log; nenhum kernel real)
    printf 'Linux version 7.3\nRun /init\n' > "$d/stale.log"
    expect_fail "log stale + qemu rc=1" env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 QEMU_SMOKE_LOG="$d/stale.log" STUB_WRITE=0 STUB_RC=1 STUB_LINES=x bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_fail "initramfs sem /init" env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Linux version 7.3\nKernel panic: VFS: Unable to mount root fs')" bash "$0" "$d/Image" "$d/rodin.dtb" "$d/initrd"
    expect_fail "gic abort + VFS"     env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Linux version 7.3\nsynchronous external abort\ngic_of_init\nKernel panic: VFS: Unable to mount root fs')" bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_fail "initramfs magic errado" bash "$0" "$d/Image" "$d/rodin.dtb" "$d/badinitrd"
    expect_fail "init sem RODIN_INITRAMFS_OK" env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Linux version 7.3\nRun /init as init process')" bash "$0" "$d/Image" "$d/rodin.dtb" "$d/initrd"
    expect_fail "panic antes marcador" env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Linux version 7.3\nKernel panic - not syncing: early\nRun /init')" bash "$0" "$d/Image" "$d/rodin.dtb"
    # --virt fail-closed: só Run /init (+OK c/ initramfs), zero panic, rc=0
    expect_fail "--virt panic VFS"    env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Linux version 7.3\nKernel panic - not syncing: VFS: Unable to mount root fs')" bash "$0" --virt "$d/Image"
    expect_fail "--virt Freeing só"   env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Linux version 7.3\nFreeing unused kernel image')" bash "$0" --virt "$d/Image"
    expect_fail "--virt panic pós-OK" env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Linux version 7.3\nRun /init as init process\nRODIN_INITRAMFS_OK\nKernel panic - not syncing: late')" bash "$0" --virt "$d/Image" "$d/initrd"
    expect_fail "--virt OK rc=124"    env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_RC=124 STUB_LINES="$(printf 'Linux version 7.3\nRun /init as init process\nRODIN_INITRAMFS_OK')" bash "$0" --virt "$d/Image" "$d/initrd"
    expect_fail "--virt Run pré-Linux" env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Run /init as init process\nLinux version 7.3')" bash "$0" --virt "$d/Image"
    printf 'Linux version 7.3\nRun /init\nRODIN_INITRAMFS_OK\n' > "$d/stale-alvo.log"
    ln -s "$d/stale-alvo.log" "$d/stale-link.log"
    expect_fail "--virt log stale symlink" env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 QEMU_SMOKE_LOG="$d/stale-link.log" STUB_WRITE=0 STUB_RC=1 STUB_LINES=x bash "$0" --virt "$d/Image" "$d/initrd"
    grep -a -q "RODIN_INITRAMFS_OK" "$d/stale-alvo.log" || { echo "SELFTEST_FAIL: alvo do symlink stale foi apagado/truncado" >&2; fails=$((fails+1)); }
    expect_fail "log é a Image"       env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 QEMU_SMOKE_LOG="$d/Image" STUB_LINES=x bash "$0" --virt "$d/Image"
    [ -s "$d/Image" ] || { echo "SELFTEST_FAIL: Image apagada via QEMU_SMOKE_LOG" >&2; fails=$((fails+1)); }
    expect_fail "log /dev/null"       env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 QEMU_SMOKE_LOG=/dev/null STUB_LINES=x bash "$0" --virt "$d/Image"
    expect_fail "marcador pre-Linux dtb" env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Run /init as init process\nLinux version 7.3.11')" bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_fail "versao errada 6.6"    env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Linux version 6.6.166\nRun /init as init process')" bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_fail "initrd panic pos-OK"  env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Linux version 7.3.11\nRun /init as init process\nRODIN_INITRAMFS_OK\nKernel panic - not syncing: late')" bash "$0" "$d/Image" "$d/rodin.dtb" "$d/initrd"
    expect_fail "initrd rc=124 pos-OK" env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_RC=124 STUB_LINES="$(printf 'Linux version 7.3.11\nRun /init as init process\nRODIN_INITRAMFS_OK')" bash "$0" "$d/Image" "$d/rodin.dtb" "$d/initrd"
    expect_fail "qemu falso sem --version" env QEMU_BIN=/bin/true QEMU_SMOKE_TIMEOUT=3 bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_fail "log com virgula"      env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 QEMU_SMOKE_LOG="$d/a,b.log" STUB_LINES=x bash "$0" --virt "$d/Image"
    expect_fail "log dir inexistente" env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 QEMU_SMOKE_LOG="$d/sem-dir/qemu.log" STUB_LINES=x bash "$0" --virt "$d/Image"
    # controle positivo: sem ele, script que sempre falha passaria nos negativos
    expect_pass() {
        local name="$1"; shift
        if "$@" >/dev/null 2>&1; then echo "selftest ok (aceitou): $name";
        else echo "SELFTEST_FAIL: $name devia passar e falhou" >&2; fails=$((fails+1)); fi
    }
    expect_pass "stub Run /init"      env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Linux version 7.3\nRun /init as init process')" bash "$0" "$d/Image" "$d/rodin.dtb"
    expect_pass "stub initramfs OK"    env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Linux version 7.3\nRun /init as init process\nRODIN_INITRAMFS_OK')" bash "$0" "$d/Image" "$d/rodin.dtb" "$d/initrd"
    expect_pass "--virt stub Run /init" env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_ARGS="$d/args.txt" STUB_LINES="$(printf 'Linux version 7.3\nRun /init as init process')" bash "$0" --virt "$d/Image"
    expect_pass "log binario/NUL"      env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_BINARY=1 STUB_LINES="$(printf 'Linux version 7.3\nRun /init as init process\nRODIN_INITRAMFS_OK')" bash "$0" --virt "$d/Image" "$d/initrd"
    expect_pass "--virt initramfs OK"  env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=3 STUB_LINES="$(printf 'Linux version 7.3\nRun /init as init process\nRODIN_INITRAMFS_OK')" bash "$0" --virt "$d/Image" "$d/initrd"
    if [ ! -s "$d/args.txt" ]; then
        echo "SELFTEST_FAIL: stub nao registrou args (--virt sem -dtb nao provado)" >&2; fails=$((fails+1))
    elif grep -a -q -- "-dtb" "$d/args.txt"; then
        echo "SELFTEST_FAIL: --virt passou -dtb ao QEMU" >&2; fails=$((fails+1))
    else echo "selftest ok (rejeitou): --virt sem -dtb"; fi
    # teto de parede: timeout=60 tem que rodar 55s + kill-after 5s
    cap_out="$(env QEMU_BIN="$d/qemu-stub" QEMU_SMOKE_TIMEOUT=60 STUB_LINES="$(printf 'Linux version 7.3.11\nRun /init as init process')" bash "$0" "$d/Image" "$d/rodin.dtb" 2>&1)" || { echo "SELFTEST_FAIL: timeout=60 stub devia passar" >&2; fails=$((fails+1)); }
    case "$cap_out" in *"run=55s kill-after=5s"*) echo "selftest ok (aceitou): timeout=60 capado run=55s+5s";; *) echo "SELFTEST_FAIL: timeout=60 sem cap run=55s: $cap_out" >&2; fails=$((fails+1));; esac
    [ "$fails" = 0 ] || fail "self-test: $fails casos errados"
    echo "QEMU_SMOKE_SELFTEST_OK: 40/40 negativos rejeitados + 6/6 positivos stub (fail-closed)"
}

case "${1:-}" in
    --self-test) [ $# -eq 1 ] || fail "--self-test não aceita args extras"; self_test ;;
    --virt) [ $# -le 3 ] || fail "args demais (máx --virt Image [initramfs])"; run_smoke "${2:-}" "--virt" "${3:-}" ;;
    -h|--help) [ $# -eq 1 ] || fail "--help não aceita args extras"; sed -n '2,31p' "$0" ;;
    *) run_smoke "$@" ;;
esac
