#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Crypto/HWRNG rodin (MT6899) fail-closed -- NAO-FLASHABLE, HW=0.

Furo que fecha (main 0a52ed093fb8): rodin_defconfig ligava, como =m,
drivers de crypto/HWRNG de outro SoC (HiSilicon TRNG/SEC2/ZIP/HPRE,
ARM CCREE/CCTRNG) e CONFIG_TEE/OPTEE=y + AF_ALG (CRYPTO_USER/
USER_API_RNG/BENCHMARK), mas nenhum mt6899*.dts/.dtsi descreve no
crypto/rng/tee -- ou seja, modulo morto compilado no mini-build sem
hardware que o vincule, e superficie AF_ALG/TEE sem consumidor.
Sem endereco/compatible MT6899 medido, nao se inventa no TRNG:
desliga-se tudo e o pin explicito "# CONFIG_X is not set" faz o
mini-build reprovar se o Kconfig religar por select/default.

Mantido de proposito: HW_RANDOM+VIRTIO (entropia do QEMU smoke) e o
crypto de software do FBE (ADIANTUM/HCTR2/CHACHA20POLY1305).
Religar qualquer OFF exige, na mesma mudanca: no DTS com
compatible/reg medidos, driver portado e remocao do pin aqui.

Extensao (furo da lista fechada de 11 OFF): enumerar simbolo a
simbolo deixava passar classes inteiras religadas em defconfig,
seed-off ou fragmento rodin-73-*.config -- AF_ALG completo
(CRYPTO_USER_API{,_HASH,_SKCIPHER,_AEAD}), qualquer HW_RANDOM_*
estrangeiro fora da allowlist {HW_RANDOM, HW_RANDOM_VIRTIO},
qualquer CRYPTO_DEV_* (acelerador de outro SoC) e
RANDOM_TRUST_{CPU,BOOTLOADER} (confiar entropia da CPU/bootloader
sem medicao no rodin) -- alem de no mitee no DTS e
random.trust_{cpu,bootloader}=on em bootargs, que religam pela
porta dos fundos o que o config desligou. Para essas classes a
regra e "proibido ligado" (=y/=m em qualquer config/fragmento),
sem exigir pin "# ... is not set": o HEAD nao traz esses pins e
exigi-los seria mudanca de CONFIG, fora desta lane; o pin
explicito continua sendo o passo seguinte se um dia se quiser
travar tambem default de Kconfig.

Extensao (furo do glob mt6899*): varrer so mt6899*.dts/.dtsi
deixava um arquivo extra (rodin-extra.dtsi, ou ../rodin-evil.dtsi
fora de mediatek/) entrar por #include no mt6899-rodin.dts com no
mitee/rng sem nunca ser varrido -- o dtc compila o include, o
checker nao via. Agora varre todo *.dts/.dtsi/.dtso sob
dts/mediatek e segue, recursivamente, #include//include/ de
arquivo DTS alcancado (inclusive fora da pasta); include DTS que
nao resolve e erro, nao silencio. Header .h (<dt-bindings/...>)
segue fora: nao descreve no e nao existe na arvore minima.

Extensao (tres furos da varredura): (1) include .h era pulado sem
olhar -- um evil.h na arvore, incluido do mt6899-rodin.dts com no
rng dentro, compila no dtc e nunca era varrido; agora .h que
resolve na arvore (dir do arquivo, mediatek/, include/) e varrido
como DTS, e so o .h que nao resolve (dt-bindings do upstream fora
da arvore minima) segue pulado. (2) random.trust_* so era barrado
em bootargs do DTS; CONFIG_CMDLINE="... random.trust_cpu=on" com
CONFIG_CMDLINE_FORCE=y religa o mesmo trust pelo config, sem
tocar em simbolo proibido -- agora qualquer valor de config com
trust ligado reprova. (3) comentario era removido por regex cega
a string: a = "/*"; ... no rng ...; b = "*/"; fazia o strip
engolir o no entre as duas strings, que o dtc ve intacto -- agora
o strip respeita string/char e so remove comentario de verdade.

Extensao (furo do "# include"): o DTS do kernel passa pelo cpp,
que aceita espaco/comentario entre "#" e "include" ("# include
../evil.dtsi" compila igual); o checker so reconhecia
"#include" colado e pulava a linha em silencio, sem seguir o
include nem varrer o arquivo. Agora "# include" e reconhecido
e seguido como qualquer include (fail-closed se nao resolver).

Extensao (furo do escape, lote 0438): o dtc decodifica escape C
em string DTS, entao compatible "mediatek,mt6899-\\x72ng" vira
"...-rng" no DTB e bootargs "random.trust_cpu=\\x6fn" vira
"=on", sem o texto cru conter rng/on -- a regex proibida nao
via nenhum dos dois. A busca proibida agora roda tambem sobre
o texto com escapes \\xNN/\\NNN decodificados.
"""
import argparse
import pathlib
import re
import sys

OFF = [
    "CONFIG_HW_RANDOM_HISI_TRNG", "CONFIG_HW_RANDOM_CCTRNG",
    "CONFIG_TEE", "CONFIG_OPTEE",
    "CONFIG_CRYPTO_USER", "CONFIG_CRYPTO_BENCHMARK",
    "CONFIG_CRYPTO_USER_API_RNG", "CONFIG_CRYPTO_DEV_CCREE",
    "CONFIG_CRYPTO_DEV_HISI_SEC2", "CONFIG_CRYPTO_DEV_HISI_ZIP",
    "CONFIG_CRYPTO_DEV_HISI_HPRE",
]
ON = ["CONFIG_HW_RANDOM=y", "CONFIG_HW_RANDOM_VIRTIO=y",
      "CONFIG_CRYPTO_ADIANTUM=y", "CONFIG_CRYPTO_HCTR2=y",
      "CONFIG_CRYPTO_CHACHA20POLY1305=y"]
# Classes proibidas ligadas em qualquer config/fragmento (sem pin
# exigido, ver docstring): AF_ALG alem do RNG ja pinado e confiar
# na entropia da CPU/bootloader sem medicao.
FORBIDDEN_ON = {
    "CONFIG_CRYPTO_USER_API", "CONFIG_CRYPTO_USER_API_HASH",
    "CONFIG_CRYPTO_USER_API_SKCIPHER", "CONFIG_CRYPTO_USER_API_AEAD",
    "CONFIG_RANDOM_TRUST_CPU", "CONFIG_RANDOM_TRUST_BOOTLOADER",
}
# Unicos HW_RANDOM permitidos; qualquer outro HW_RANDOM_* ligado e
# driver de TRNG sem no MT6899 medido (estrangeiro ou inventado).
HW_RANDOM_ALLOW = {"CONFIG_HW_RANDOM", "CONFIG_HW_RANDOM_VIRTIO"}


def forbidden_on(sym):
    """Motivo se sym ligado e proibido por classe, senao None."""
    if sym in FORBIDDEN_ON:
        return "AF_ALG/trust sem consumidor nem medicao no rodin"
    if sym.startswith("CONFIG_HW_RANDOM_") and sym not in HW_RANDOM_ALLOW:
        return "HW_RANDOM estrangeiro sem no MT6899"
    if sym.startswith("CONFIG_CRYPTO_DEV_"):
        return "CRYPTO_DEV de outro SoC sem no MT6899"
    return None


# Compatible de crypto/rng/tee estrangeiro ou inventado no DTS, no
# mitee (TEE MediaTek sem medicao), seed fixa no chosen (entropia/
# KASLR inventada = fail-open) e trust via bootargs.
# Qualquer vendor: limitar a mediatek,/hisi/ccree deixava passar
# compatible estrangeiro ("qcom,msm-rng", "st,stm32-rng",
# "rockchip,crypto", "qcom,tee") -- no sem medicao MT6899 igual.
# kstrtobool aceita t/true/y/yes/on/1; bool sem "=valor" tambem
# liga (random.trust_cpu pelado em bootargs = true); "=off" segue
# legitimo. Vale p/ bootargs do DTS e p/ valor de config
# (CONFIG_CMDLINE), senao o trust volta pelo config.
_TRUST = (r'random\.trust_(?:cpu|bootloader)'
          r'(?:\s*=\s*(?:on|1|y|yes|true|t)\b|(?=[\s";]|$))')
TRUST_RE = re.compile(_TRUST, re.I)
DTS_FORBIDDEN = re.compile(
    r'"[^"\n]*(hisi|ccree|rng|trng|crypto|tee|trustzone|optee|arm,ffa)[^"\n]*"'
    r'|\b(kaslr-seed|rng-seed)\b'
    r'|\bmitee\b'
    r'|' + _TRUST,
    re.I)
# #include "x.dtsi" / #include <x.dtsi> / /include/ "x.dtsi".
DTS_INCLUDE = re.compile(
    r'^[ \t]*(?:#[ \t]*include(?:_next)?|/include/)[ \t]*(?:"([^"]+)"|<([^>]+)>)', re.M)
DTS_SUFFIXES = (".dts", ".dtsi", ".dtso")
CFG_LINE = re.compile(r"^(CONFIG_[A-Za-z0-9_]+)=(.+)$")
CFG_OFF = re.compile(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$")


def strip_comments(text):
    """Remove // e /* */ respeitando string/char.

    Regex cega a string engolia o que estivesse entre um "/*" e um
    "*/" dentro de strings (no rng incluso); o dtc ve as strings
    intactas, entao o checker tambem tem que ver.
    """
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join("\n" if ch == "\n" else " "
                               for ch in text[i:j]))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def parse_cfg(path, errors):
    """Retorna {simbolo: valor|None}; duplicado/malformado = erro."""
    seen = {}
    if not path.is_file() or path.stat().st_size == 0:
        errors.append(f"ausente/vazio: {path}")
        return seen
    for n, line in enumerate(path.read_text().splitlines(), 1):
        m = CFG_LINE.match(line) or CFG_OFF.match(line)
        if m:
            sym = m.group(1)
            if sym in seen:
                errors.append(f"{path.name}:{n} simbolo duplicado {sym}")
            seen[sym] = m.group(2) if m.re is CFG_LINE else None
            if seen[sym] and TRUST_RE.search(seen[sym]):
                errors.append(f"{path.name}:{n} trust via config: "
                              f"{sym}={seen[sym]}")
        elif line.startswith("CONFIG_") or line.startswith("# CONFIG_"):
            errors.append(f"{path.name}:{n} linha malformada: {line!r}")
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = pathlib.Path(ap.parse_args().root)
    errors = []
    cfgdir = root / "arch/arm64/configs"
    for name in ("rodin_defconfig", "seed-off.config"):
        seen = parse_cfg(cfgdir / name, errors)
        for sym in OFF:
            if sym not in seen:
                errors.append(f"{name}: pin ausente '# {sym} is not set'")
            elif seen[sym] is not None:
                errors.append(f"{name}: {sym}={seen[sym]} (sem no MT6899)")
        for line in ON:
            sym, val = line.split("=")
            if seen.get(sym) != val:
                errors.append(f"{name}: {line} ausente/alterado")
        for sym, val in sorted(seen.items()):
            reason = forbidden_on(sym) if val is not None else None
            if reason and sym not in OFF:
                errors.append(f"{name}: {sym}={val} ({reason})")
    # Fragmento nao pode religar por tras do defconfig.
    frags = sorted(cfgdir.glob("rodin-73-*.config"))
    if not frags:
        errors.append("nenhum fragmento rodin-73-*.config (root errado?)")
    for frag in frags:
        seen = parse_cfg(frag, errors)
        for sym in OFF:
            if seen.get(sym) is not None:
                errors.append(f"{frag.name}: religa {sym}={seen[sym]}")
        for sym, val in sorted(seen.items()):
            reason = forbidden_on(sym) if val is not None else None
            if reason and sym not in OFF:
                errors.append(f"{frag.name}: religa {sym}={val} ({reason})")
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    # Semente: TODO *.dts/.dtsi/.dtso sob mediatek/ (nao so
    # mt6899*); depois segue include DTS recursivamente, inclusive
    # para fora da pasta (../), que e onde o glob nao alcancava.
    seeds = sorted(p for s in DTS_SUFFIXES for p in dtsdir.rglob(f"*{s}"))
    if not any(p.name.startswith("mt6899") for p in seeds):
        errors.append("nenhum mt6899*.dts/.dtsi (root errado?)")
    queue, seen_dts = list(seeds), set()
    while queue:
        f = queue.pop()
        try:
            key = f.resolve()
        except OSError:
            key = f.absolute()
        if key in seen_dts:
            continue
        seen_dts.add(key)
        text = strip_comments(f.read_text())
        # dtc decodifica escape C em string: "\x72ng" e "rng" no
        # DTB, "trust_cpu=\x6fn" e "=on". Busca tambem decodificado.
        decoded = re.sub(
            r"\\x([0-9a-fA-F]{1,2})|\\([0-7]{1,3})",
            lambda m: chr(int(m.group(1) or m.group(2),
                              16 if m.group(1) else 8)), text)
        for m in DTS_FORBIDDEN.finditer(decoded):
            errors.append(f"{f.name}: crypto/rng/tee proibido: {m.group(0)}")
        for line in text.splitlines():
            s = line.strip()
            if not (re.match(r"#[ \t]*include(?:_next)?\b", s)
                    or s.startswith("/include/")):
                continue
            m = DTS_INCLUDE.match(line)
            if not m:
                errors.append(f"{f.name}: include nao parseavel: {s!r}")
                continue
            inc = m.group(1) or m.group(2)
            if not inc.endswith(DTS_SUFFIXES + (".h",)):
                errors.append(f"{f.name}: include nao-DTS/.h: {inc!r}")
                continue
            cand = next((c for c in (f.parent / inc, dtsdir / inc,
                                     root / "include" / inc)
                         if c.is_file()), None)
            if cand is None and inc.endswith(".h"):
                continue  # dt-bindings do upstream, fora da arvore
            if cand is None:
                errors.append(f"{f.name}: include DTS nao resolve: {inc!r}")
            else:
                # .h que resolve na arvore e varrido como DTS: pode
                # descrever no, e o dtc compila o que ele traz.
                queue.append(cand)
    dts = sorted(seen_dts)
    if errors:
        print("FAIL crypto/hwrng fail-closed:", file=sys.stderr)
        for e in errors:
            print(f"  {e}", file=sys.stderr)
        return 1
    print(f"crypto/hwrng OK: {len(OFF)} OFF pinados, AF_ALG/HW_RANDOM_*/"
          f"CRYPTO_DEV_*/RANDOM_TRUST_* desligados, {len(frags)} "
          f"fragmentos limpos, {len(dts)} DTS sem no crypto/rng/tee/mitee")
    return 0


if __name__ == "__main__":
    sys.exit(main())
