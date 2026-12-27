#!/usr/bin/env python3
"""Completude do artifact de build rodin 7.3 (NAO-FLASHABLE, HW=0).

Exige Image+DTB+.config+System.map+SHA256SUMS do MESMO run em
.kernel-out, com magic/header/simbolos validados e SHA256SUMS cobrindo
exatamente Image+DTB+.config+System.map (nem a mais, nem a menos),
hashes conferindo byte a byte. Fail-closed: qualquer excecao = FAIL.
Stdlib apenas. Uso: check-build-artifacts.py <dir .kernel-out>
"""
import hashlib
import pathlib
import re
import sys

IMAGE = "arch/arm64/boot/Image"
DTB = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb"
REQUIRED = [IMAGE, DTB, ".config", "System.map", "SHA256SUMS"]
COVERED = [IMAGE, DTB, ".config", "System.map"]
DTB_MAGIC = b"\xd0\x0d\xfe\xed"  # 0xd00dfeed big-endian
IMAGE_MAGIC = b"ARM\x64"  # offset 56 do header arm64
MAP_LINE = re.compile(r"^([0-9a-fA-F]+) ([A-Za-z]) (\S+)$")
SHA_LINE = re.compile(r"^([0-9a-f]{64}) [ *](\S.*)$")


def fail(msg):
    print(f"FAIL build-artifacts: {msg}", file=sys.stderr)
    return 1


def main(argv):
    if len(argv) != 2:
        return fail("uso: check-build-artifacts.py <dir .kernel-out>")
    root = pathlib.Path(argv[1])
    try:
        blobs = {}
        for rel in REQUIRED:
            p = root / rel
            if not p.is_file():
                return fail(f"ausente: {rel}")
            data = p.read_bytes()
            if not data:
                return fail(f"vazio: {rel}")
            blobs[rel] = data

        img = blobs[IMAGE]
        if len(img) < 64 or img[56:60] != IMAGE_MAGIC:
            return fail(f"{IMAGE}: magic arm64 ausente no offset 56 "
                        f"(truncada ou nao-Image, {len(img)} bytes)")

        dtb = blobs[DTB]
        if len(dtb) < 40 or dtb[:4] != DTB_MAGIC:
            return fail(f"{DTB}: magic DTB invalido "
                        f"({dtb[:4].hex() if dtb else 'vazio'} != d00dfeed)")
        totalsize = int.from_bytes(dtb[4:8], "big")
        if totalsize != len(dtb):
            return fail(f"{DTB}: totalsize {totalsize} != tamanho "
                        f"{len(dtb)} (truncado/adulterado)")

        symbols = {}
        prev = -1
        for lineno, line in enumerate(
                blobs["System.map"].decode("utf-8", "strict")
                .splitlines(), 1):
            if not line.strip():
                continue
            m = MAP_LINE.match(line.strip())
            if not m:
                return fail(f"System.map:{lineno}: linha malformada: "
                            f"{line[:80]!r}")
            addr = int(m.group(1), 16)
            if addr < prev:
                return fail(f"System.map:{lineno}: endereco decrescente "
                            f"{addr:#x} < {prev:#x}")
            prev = addr
            symbols[m.group(3)] = addr
        for sym in ("_text", "__init_begin"):
            if sym not in symbols:
                return fail(f"System.map: simbolo ausente: {sym}")

        listed = {}
        for lineno, line in enumerate(
                blobs["SHA256SUMS"].decode("utf-8", "strict")
                .splitlines(), 1):
            if not line.strip():
                continue
            m = SHA_LINE.match(line.strip())
            if not m:
                return fail(f"SHA256SUMS:{lineno}: linha malformada: "
                            f"{line[:80]!r}")
            name = m.group(2).strip()
            if name in listed:
                return fail(f"SHA256SUMS: duplicado: {name}")
            listed[name] = m.group(1)
        if set(listed) != set(COVERED):
            return fail("SHA256SUMS: cobertura exata exigida "
                        f"{sorted(COVERED)}; extra="
                        f"{sorted(set(listed) - set(COVERED))} ausente="
                        f"{sorted(set(COVERED) - set(listed))}")
        for rel in COVERED:
            digest = hashlib.sha256(blobs[rel]).hexdigest()
            if digest != listed[rel]:
                return fail(f"SHA256SUMS: hash diverge: {rel} "
                            f"(manifesto {listed[rel]} != real {digest})")
    except Exception as exc:  # fail-closed: excecao nunca vira PASS
        return fail(f"excecao: {type(exc).__name__}: {exc}")
    print("PASS build-artifacts: Image+DTB+.config+System.map+SHA256SUMS "
          "do mesmo run conferem (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
