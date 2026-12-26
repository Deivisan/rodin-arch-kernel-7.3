#!/usr/bin/env bash
# make-initramfs-min.sh — initramfs mínimo p/ QEMU smoke 7.3 rodin (--virt).
# NAO-FLASHABLE, HW=0: só emulador. Gera cpio newc + gzip determinístico
# (mtime/uid/gid zerados, gzip -n) com /init estático aarch64 que imprime
# RODIN_INITRAMFS_OK no console e desliga via reboot(RB_POWER_OFF).
# /dev/console (c 5:1) e /dev/null (c 1:3) entram no cpio via python3,
# sem mknod/root. Fail-closed: qualquer dúvida = rc!=0, nunca "|| true".
#
# Uso:
#   scripts/make-initramfs-min.sh <saida.cpio.gz>
#   CROSS_COMPILE=aarch64-linux-gnu- scripts/make-initramfs-min.sh out.cpio.gz
#   scripts/make-initramfs-min.sh --self-test   # só negativos
set -u

CROSS_COMPILE="${CROSS_COMPILE:-aarch64-linux-gnu-}"
fail() { echo "INITRAMFS_MIN_FAIL: $*" >&2; exit 1; }

build() {
    local out="$1" cc="${CROSS_COMPILE}gcc"
    [ -n "$out" ] || fail "saída não informada"
    [ ! -d "$out" ] || fail "saída é diretório: $out"
    case "$out" in */*) [ -d "${out%/*}" ] || fail "diretório de saída inexistente: ${out%/*}" ;; esac
    command -v "$cc" >/dev/null 2>&1 || fail "cross gcc não encontrado: $cc"
    command -v python3 >/dev/null 2>&1 || fail "python3 não encontrado"
    command -v gzip >/dev/null 2>&1 || fail "gzip não encontrado"
    command -v readelf >/dev/null 2>&1 || fail "readelf não encontrado"

    local d; d="$(mktemp -d)" || fail "mktemp -d falhou"
    trap "rm -rf '$d'" EXIT
    cat >"$d/init.c" <<'EOF'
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
    python3 - "$d/init" >"$d/initramfs.cpio" <<'PY' || fail "gerar cpio newc falhou"
import sys
init = open(sys.argv[1], "rb").read()
# (nome, modo, rdev_maior, rdev_menor, dados)
entries = [
    (".", 0o040755, 0, 0, b""),
    ("dev", 0o040755, 0, 0, b""),
    ("dev/console", 0o020600, 5, 1, b""),
    ("dev/null", 0o020666, 1, 3, b""),
    ("proc", 0o040755, 0, 0, b""),
    ("sys", 0o040755, 0, 0, b""),
    ("init", 0o100755, 0, 0, init),
    ("TRAILER!!!", 0, 0, 0, b""),
]
out = sys.stdout.buffer
for ino, (name, mode, rmaj, rmin, data) in enumerate(entries, 1):
    nb = name.encode() + b"\0"
    fields = [ino, mode, 0, 0, 1, 0, len(data), 0, 0, rmaj, rmin,
              len(nb), 0]
    hdr = b"070701" + b"".join(b"%08x" % v for v in fields)
    out.write(hdr + nb)
    out.write(b"\0" * (-(len(hdr) + len(nb)) % 4))
    out.write(data)
    out.write(b"\0" * (-len(data) % 4))
out.write(b"\0" * (-out.tell() % 512))
PY
    [ -s "$d/initramfs.cpio" ] || fail "cpio gerado vazio"
    gzip -n -9 -c "$d/initramfs.cpio" >"$d/initramfs.cpio.gz" \
        || fail "gzip falhou"
    gzip -t "$d/initramfs.cpio.gz" || fail "gzip -t reprovou a saída"
    cp "$d/initramfs.cpio.gz" "$out" || fail "copiar p/ $out falhou"
    [ -s "$out" ] || fail "saída vazia: $out"
    echo "INITRAMFS_MIN_OK: $out $(stat -c%s "$out") bytes sha256=$(sha256sum "$out" | cut -d' ' -f1)"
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
    [ "$fails" = 0 ] || fail "self-test: $fails negativos não rejeitados"
    echo "INITRAMFS_MIN_SELFTEST_OK: 5/5 negativos rejeitados (fail-closed)"
}

case "${1:-}" in
    --self-test) self_test ;;
    -h|--help) sed -n '2,14p' "$0" ;;
    *) [ $# -eq 1 ] || fail "uso: $0 <saida.cpio.gz>"; build "$1" ;;
esac
