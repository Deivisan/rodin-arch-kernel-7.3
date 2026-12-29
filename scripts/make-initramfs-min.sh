#!/usr/bin/env bash
# make-initramfs-min.sh — initramfs mínimo p/ QEMU smoke 7.3 rodin (--virt).
# NAO-FLASHABLE, HW=0: só emulador. Gera cpio newc + gzip determinístico
# (mtime/uid/gid zerados, gzip -n) cujo /init imprime RODIN_INITRAMFS_OK
# no console e desliga (poweroff, fallback halt). Sem rede, sem escrita
# em disco: só devtmpfs/proc/sysfs em RAM. Fail-closed: qualquer dúvida
# = rc!=0, nunca sucesso silencioso.
#
# Dois /init possíveis, ambos aarch64 estáticos:
#   C (padrão): compilado na hora com ${CROSS_COMPILE}gcc -static.
#   busybox:    binário busybox estático fornecido; /init é script
#               #!/bin/busybox sh chamando os applets por caminho.
#
# Uso:
#   scripts/make-initramfs-min.sh <saida.cpio.gz|->
#   CROSS_COMPILE=aarch64-linux-gnu- scripts/make-initramfs-min.sh out.cpio.gz
#   scripts/make-initramfs-min.sh --busybox <busybox-arm64> <saida.cpio.gz|->
#   scripts/make-initramfs-min.sh --list <arquivo.cpio.gz|->
#   scripts/make-initramfs-min.sh --self-test   # só negativos
# Saída "-" = cpio.gz binário no stdout (status vai p/ stderr).
set -uo pipefail

CROSS_COMPILE="${CROSS_COMPILE:-aarch64-linux-gnu-}"
fail() { echo "INITRAMFS_MIN_FAIL: $*" >&2; exit 1; }

validate_out() {
    local out="$1"
    [ -n "$out" ] || fail "saída não informada"
    [ "$out" = "-" ] && return 0
    [ ! -d "$out" ] || fail "saída é diretório: $out"
    case "$out" in */*) [ -d "${out%/*}" ] || fail "diretório de saída inexistente: ${out%/*}" ;; esac
}

need_tools() {
    local t
    for t in python3 gzip readelf; do
        command -v "$t" >/dev/null 2>&1 || fail "$t não encontrado"
    done
}

# Empacota o cpio newc determinístico no stdout.
# $1=modo (c|busybox) $2=/init compilado (modo c) $3=busybox (modo busybox)
# /dev/console (c 5:1) e /dev/null (c 1:3) entram via python3, sem root.
pack_cpio() {
    python3 - "$1" "$2" "$3" <<'PY'
import sys

mode, init_path, busybox_path = sys.argv[1], sys.argv[2], sys.argv[3]
if mode == "busybox":
    init = (
        "#!/bin/busybox sh\n"
        "# /init mínimo rodin 7.3 (busybox estático): marcador + poweroff.\n"
        "# Sem rede, sem escrita em disco: só devtmpfs/proc/sysfs em RAM.\n"
        "# NAO-FLASHABLE, HW=0: só QEMU smoke.\n"
        "/bin/busybox mount -t devtmpfs devtmpfs /dev 2>/dev/null\n"
        "/bin/busybox mount -t proc proc /proc 2>/dev/null\n"
        "/bin/busybox mount -t sysfs sysfs /sys 2>/dev/null\n"
        "/bin/busybox echo RODIN_INITRAMFS_OK\n"
        "/bin/busybox sync\n"
        "/bin/busybox poweroff -f\n"
        "/bin/busybox halt -f\n"
        "while :; do /bin/busybox sleep 3600; done\n"
    ).encode()
    busybox = open(busybox_path, "rb").read()
    if not busybox:
        sys.exit("busybox vazio no empacotamento")
else:
    init = open(init_path, "rb").read()
    busybox = b""
# (nome, modo, rdev_maior, rdev_menor, dados)
entries = [
    (".", 0o040755, 0, 0, b""),
    ("dev", 0o040755, 0, 0, b""),
    ("dev/console", 0o020600, 5, 1, b""),
    ("dev/null", 0o020666, 1, 3, b""),
    ("proc", 0o040755, 0, 0, b""),
    ("sys", 0o040755, 0, 0, b""),
]
if mode == "busybox":
    entries += [
        ("bin", 0o040755, 0, 0, b""),
        ("bin/busybox", 0o100755, 0, 0, busybox),
    ]
entries += [
    ("init", 0o100755, 0, 0, init),
    ("TRAILER!!!", 0, 0, 0, b""),
]
out = sys.stdout.buffer
# stdout pode ser pipe (gzip): tell() faz seek e quebra (Illegal seek
# no CI); contar bytes escritos na mao, saida identica/deterministica.
total = 0
def emite(b):
    global total
    out.write(b)
    total += len(b)
for ino, (name, emode, rmaj, rmin, data) in enumerate(entries, 1):
    nb = name.encode() + b"\0"
    fields = [ino, emode, 0, 0, 1, 0, len(data), 0, 0, rmaj, rmin,
              len(nb), 0]
    hdr = b"070701" + b"".join(b"%08x" % v for v in fields)
    emite(hdr + nb)
    emite(b"\0" * (-(len(hdr) + len(nb)) % 4))
    emite(data)
    emite(b"\0" * (-len(data) % 4))
emite(b"\0" * (-total % 512))
PY
}

build() {
    local out="$1" cc="${CROSS_COMPILE}gcc"
    validate_out "$out"
    command -v "$cc" >/dev/null 2>&1 || fail "cross gcc não encontrado: $cc"
    # Cross-gcc sem libc do alvo (apt --no-install-recommends derruba
    # o Recommends libc6-dev-arm64-cross) so aparece como
    # bits/wordsize.h ausente no compile. Preflight nomeia a causa;
    # /init segue -static fail-closed, nenhum gate afrouxado.
    printf '#include <stdio.h>\nint main(void){return 0;}\n' \
        | "$cc" -static -x c - -o /dev/null 2>/dev/null \
        || fail "libc do alvo ausente p/ $cc (instale libc6-dev-arm64-cross)"
    need_tools

    local d; d="$(mktemp -d)" || fail "mktemp -d falhou"
    trap "rm -rf '$d'" EXIT
    cat >"$d/init.c" <<'EOF' || fail "escrever init.c falhou"
/* /init mínimo do smoke QEMU rodin 7.3: marcador + poweroff. Sem shell,
 * sem rede/disco: prova só que o kernel desempacotou o initramfs e
 * executou userspace aarch64. NAO-FLASHABLE. */
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/utsname.h>
#include <unistd.h>
#include <linux/reboot.h>

static void say(int fd, const char *s)
{
	ssize_t n = (ssize_t)strlen(s);
	while (n > 0) {
		ssize_t w = write(fd, s, (size_t)n);
		if (w <= 0)
			return;
		s += w;
		n -= w;
	}
}

int main(void)
{
	int fd = open("/dev/console", O_WRONLY);
	if (fd < 0)
		fd = 1;
	/* best-effort: marcador não depende dos mounts */
	(void)mount("devtmpfs", "/dev", "devtmpfs", 0, NULL);
	(void)mount("proc", "/proc", "proc", 0, NULL);
	(void)mount("sysfs", "/sys", "sysfs", 0, NULL);
	struct utsname u;
	char buf[512];
	if (uname(&u) == 0) {
		snprintf(buf, sizeof(buf),
			 "RODIN_INITRAMFS_UNAME %s %s %s\n",
			 u.sysname, u.release, u.machine);
		say(fd, buf);
	}
	say(fd, "RODIN_INITRAMFS_OK\n");
	sync();
	(void)reboot(LINUX_REBOOT_CMD_POWER_OFF);
	for (;;)
		pause();
}
EOF
    "$cc" -static -O2 -s -Wall -Wextra -Werror \
        -o "$d/init" "$d/init.c" || fail "compilar /init falhou ($cc)"
    [ -s "$d/init" ] || fail "/init compilado vazio"
    LC_ALL=C readelf -h "$d/init" 2>/dev/null | grep -q "Machine:.*AArch64" \
        || fail "/init não é AArch64"
    if LC_ALL=C readelf -l "$d/init" 2>/dev/null | grep -q INTERP; then
        fail "/init dinâmico (INTERP presente); tem que ser estático"
    fi
    pack_cpio c "$d/init" "" >"$d/initramfs.cpio" \
        || fail "gerar cpio newc falhou"
    [ -s "$d/initramfs.cpio" ] || fail "cpio gerado vazio"
    gzip -n -9 -c "$d/initramfs.cpio" >"$d/initramfs.cpio.gz" \
        || fail "gzip falhou"
    gzip -t "$d/initramfs.cpio.gz" || fail "gzip -t reprovou a saída"
    if [ "$out" = "-" ]; then
        out_bytes="$(stat -c%s "$d/initramfs.cpio.gz")" || fail "stat da saida falhou"
        out_sha="$(sha256sum "$d/initramfs.cpio.gz" | cut -d' ' -f1)" || fail "sha256 da saida falhou"
        [ -n "$out_sha" ] || fail "sha256 da saida vazio"
        echo "INITRAMFS_MIN_OK: - $out_bytes bytes sha256=$out_sha" >&2
        cat "$d/initramfs.cpio.gz" || fail "escrever cpio.gz no stdout falhou"
    else
        cp "$d/initramfs.cpio.gz" "$out" || { rm -f -- "$out"; fail "copiar p/ $out falhou (parcial removido)"; }
        [ -s "$out" ] || fail "saída vazia: $out"
        out_bytes="$(stat -c%s "$out")" || fail "stat da saida falhou"
        out_sha="$(sha256sum "$out" | cut -d' ' -f1)" || fail "sha256 da saida falhou"
        [ -n "$out_sha" ] || fail "sha256 da saida vazio"
        echo "INITRAMFS_MIN_OK: $out $out_bytes bytes sha256=$out_sha"
    fi
}

build_busybox() {
    local bb="$1" out="$2"
    validate_out "$out"
    need_tools
    [ -n "$bb" ] || fail "busybox não informado"
    [ -f "$bb" ] || fail "busybox não encontrado: $bb"
    [ -x "$bb" ] || fail "busybox não executável: $bb"
    [ -s "$bb" ] || fail "busybox vazio: $bb"
    LC_ALL=C readelf -h "$bb" 2>/dev/null | grep -q "Machine:.*AArch64" \
        || fail "busybox não é ELF AArch64: $bb"
    if LC_ALL=C readelf -l "$bb" 2>/dev/null | grep -q INTERP; then
        fail "busybox dinâmico (INTERP presente); tem que ser estático: $bb"
    fi
    python3 - "$bb" <<'PY' || fail "busybox sem applets obrigatórios (sh/echo/mount/poweroff/halt): $bb"
import sys
data = open(sys.argv[1], "rb").read()
missing = [a for a in (b"poweroff", b"halt", b"echo", b"mount")
           if a not in data]
sys.exit(1 if missing else 0)
PY
    # Streaming: sem arquivo temporário; mesmo busybox => mesmo sha256.
    if [ "$out" = "-" ]; then
        pack_cpio busybox "" "$bb" | gzip -n -9 \
            || fail "gerar initramfs busybox falhou"
        echo "INITRAMFS_MIN_OK: - (stdout, busybox=$bb)" >&2
    else
        pack_cpio busybox "" "$bb" | gzip -n -9 >"$out" \
            || { rm -f -- "$out"; fail "gerar initramfs busybox falhou (parcial removido)"; }
        [ -s "$out" ] || fail "saída vazia: $out"
        gzip -t "$out" || fail "gzip -t reprovou a saída"
        out_bytes="$(stat -c%s "$out")" || fail "stat da saida falhou"
        out_sha="$(sha256sum "$out" | cut -d' ' -f1)" || fail "sha256 da saida falhou"
        [ -n "$out_sha" ] || fail "sha256 da saida vazio"
        echo "INITRAMFS_MIN_OK: $out $out_bytes bytes sha256=$out_sha (busybox)"
    fi
}

# Lista e verifica um initramfs gerado aqui: gzip íntegro, newc válido,
# mtime zerado em tudo, /init executável, /dev/console c 5:1, marcador
# RODIN_INITRAMFS_OK presente e TRAILER. Qualquer desvio = rc!=0.
list_initramfs() {
    local src="$1"
    command -v python3 >/dev/null 2>&1 || fail "python3 não encontrado"
    if [ "$src" != "-" ] && [ ! -f "$src" ]; then
        fail "arquivo não encontrado: $src"
    fi
    # fd 3 preserva o stdin real: o heredoc abaixo ocupa o stdin do python.
    exec 3<&0
    python3 - "$src" <<'PY' || fail "verificação do initramfs reprovou: $src"
import gzip
import os
import sys

src = sys.argv[1]
raw = os.fdopen(3, "rb").read() if src == "-" else open(src, "rb").read()
if not raw:
    sys.exit("entrada vazia")
try:
    data = gzip.decompress(raw)
except Exception as exc:
    sys.exit("gzip inválido: %s" % exc)
entries = {}
order = []
off = 0
while True:
    if off + 110 > len(data):
        sys.exit("newc truncado no offset %d" % off)
    if data[off:off + 6] != b"070701":
        sys.exit("magic newc inválido no offset %d" % off)
    try:
        f = [int(data[off + 6 + 8 * i:off + 14 + 8 * i], 16)
             for i in range(13)]
    except ValueError:
        sys.exit("campo newc não-hex no offset %d" % off)
    mode, uid, gid, mtime, size = f[1], f[2], f[3], f[5], f[6]
    rmaj, rmin, namesize = f[9], f[10], f[11]
    if namesize < 1 or off + 110 + namesize > len(data):
        sys.exit("namesize inválido no offset %d" % off)
    name = data[off + 110:off + 110 + namesize - 1].decode(
        "utf-8", "strict")
    body = off + 110 + namesize
    body += -(110 + namesize) % 4
    if body + size > len(data):
        sys.exit("corpo truncado: %s" % name)
    if mtime != 0 or uid != 0 or gid != 0:
        sys.exit("não reprodutível (mtime/uid/gid != 0): %s" % name)
    entries[name] = (mode, rmaj, rmin, data[body:body + size])
    order.append(name)
    off = body + size + (-size % 4)
    if name == "TRAILER!!!":
        break
if entries.get("init", (0,))[0] != 0o100755:
    sys.exit("/init ausente ou não executável (modo != 100755)")
if entries.get("dev/console", (0, 0, 0))[:3] != (0o020600, 5, 1):
    sys.exit("/dev/console ausente ou != c 5:1 modo 020600")
if not any(b"RODIN_INITRAMFS_OK" in body
           for _, _, _, body in entries.values()):
    sys.exit("marcador RODIN_INITRAMFS_OK ausente")
for name in order:
    mode, rmaj, rmin, body = entries[name]
    print("%06o %d:%d %8d %s" % (mode, rmaj, rmin, len(body), name))
print("INITRAMFS_LIST_OK: %d entradas, marcador presente, mtime=0"
      % len(order))
PY
}

self_test() {
    local fails=0
    expect_fail() {
        local name="$1"; shift
        if "$@" >/dev/null 2>&1; then
            echo "SELFTEST_FAIL: $name devia falhar e passou" >&2
            fails=$((fails + 1))
        else
            echo "selftest ok (rejeitou): $name"
        fi
    }
    expect_fail "sem args"            bash "$0"
    expect_fail "args demais"         bash "$0" a.cpio.gz b.cpio.gz
    expect_fail "saída é diretório"   bash "$0" /tmp
    expect_fail "dir de saída some"   bash "$0" /nonexistent-dir-rodin/x.cpio.gz
    expect_fail "cross gcc ausente"   env CROSS_COMPILE=/nonexistent/aarch64- bash "$0" /tmp/rodin-initramfs-selftest.cpio.gz
    expect_fail "busybox ausente"     bash "$0" --busybox /nonexistent/busybox out.cpio.gz
    expect_fail "busybox não-ELF"     bash "$0" --busybox "$0" out.cpio.gz
    expect_fail "busybox arch/dinâmico" bash "$0" --busybox "$(command -v true)" out.cpio.gz
    expect_fail "list ausente"        bash "$0" --list /nonexistent/x.cpio.gz
    expect_fail "list lixo"           bash "$0" --list "$0"
    [ "$fails" = 0 ] || fail "self-test: $fails negativos não rejeitados"
    echo "INITRAMFS_MIN_SELFTEST_OK: 10/10 negativos rejeitados (fail-closed)"
}

case "${1:-}" in
    --self-test)
        [ $# -eq 1 ] || fail "uso: $0 --self-test"
        self_test ;;
    --list)
        [ $# -eq 2 ] || fail "uso: $0 --list <arquivo.cpio.gz|->"
        list_initramfs "$2" ;;
    --busybox)
        [ $# -eq 3 ] || fail "uso: $0 --busybox <busybox-arm64-static> <saida.cpio.gz|->"
        build_busybox "$2" "$3" ;;
    -h|--help) sed -n '2,24p' "$0" ;;
    *) [ $# -eq 1 ] || fail "uso: $0 <saida.cpio.gz|-> | --busybox <busybox> <saida|-> | --list <arquivo|->"; build "$1" ;;
esac
