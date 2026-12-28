#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Certifica um Image arm64 do rodin (MT6899, kernel 7.3) offline.

NAO-FLASHABLE, HW=0: isto nao autoriza flash/reboot/UFS/GPT. So prova,
fail-closed, que o artefato que o build diz ter produzido e o artefato
que vai ser consumido (QEMU smoke, registro de prova, handoff):

  R1  rc do build explicito e == 0. Sem --build-rc nao certifica:
      wrapper que captura BUILD_RC e segue adiante (local build machine) nao
      pode transformar build falho em Image "certificado" stale.
  R2  Image regular (symlink recusado), nao-vazio, magic arm64
      (ARM\\x64 no offset 56), image_size do header coerente com o
      tamanho do arquivo e banner "Linux version " presente
      (anti-stub/truncado). --expect-linux-version ancora a serie.
  R3  .config resolvido: COMMON_CLK_MT6899/PINCTRL_MT6899 =y
      (nunca =m/not-set/duplicado) + infra selecionada
      (COMMON_CLK_MEDIATEK, PINCTRL, ARCH_MEDIATEK =y).
  R4  System.map estrito (linha malformada = FAIL): probes clk
      top/apmixed + pinctrl como texto (t/T) e os platform_driver
      como dado (d/D/b/B), endereco kernel VA nao-zero, nome exato
      (clone .isra/.constprop sozinho nao conta). init_module/
      cleanup_module presentes = cara de modulo, FAIL.
  R5  Nenhum .ko dos tres drivers sob --out-dir (incl. .ko.zst/.xz);
      erro de varredura e FAIL, nunca skip. modules.builtin so e
      exigido com --require-modules-builtin (presenca/conteudo apos
      `make Image` ainda nao provados na maquina de build local: sem a flag ele
      nao arma falso-FAIL; com a flag, ausente/incompleto = FAIL).
  R6  SHA256 dos tres artefatos sempre calculado e emitido. Ancora
      opcional mas fail-closed quando dada: --expect-*-sha256,
      --sha256sums (tem que cobrir Image+System.map+.config, sem
      duplicado, entrada extra tem que existir e bater) ou
      --verify-cert (cert JSON de um PASS anterior: sha tem que
      bater com os arquivos atuais). Sem ancora, o cert registra
      anchored=false e serve de pino para a etapa seguinte.
  R7  --cert-out so nasce em PASS (escrita atomica tmp+rename) e um
      cert antigo no mesmo caminho e removido no inicio: FAIL nunca
      deixa PASS stale para tras. --max-age-seconds (opcional)
      recusa artefato velho/divergente entre Image e System.map.

Uso (mini-build, logo apos o make Image):
  certify-rodin-image.py --image $OUT/arch/arm64/boot/Image \\
      --system-map $OUT/System.map --config $OUT/.config \\
      --out-dir $OUT --build-rc "$build_rc" \\
      --cert-out $OUT/image-cert.json
Uso (etapa seguinte, ancorado no cert do build):
  certify-rodin-image.py ... --build-rc 0 --verify-cert image-cert.json

Exit: 0 = IMAGE_CERT_OK, 1 = qualquer violacao, 2 = uso/argumento.
Nunca imprime IMAGE_CERT_OK em FAIL.
"""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import sys
import time

REQUIRED_CONFIG = (
    "CONFIG_COMMON_CLK_MT6899",
    "CONFIG_PINCTRL_MT6899",
    "CONFIG_COMMON_CLK_MEDIATEK",
    "CONFIG_PINCTRL",
    "CONFIG_ARCH_MEDIATEK",
)
# simbolo -> tipos aceitos no System.map (nm: t/T texto, d/D/b/B dado)
REQUIRED_SYMBOLS = {
    "clk_mt6899_top_probe": "tT",
    "clk_mt6899_apmixed_probe": "tT",
    "mt6899_pinctrl_probe": "tT",
    "clk_mt6899_drv": "dDbB",
    "clk_mt6899_apmixed_drv": "dDbB",
    "mt6899_pinctrl_driver": "dDbB",
}
FORBIDDEN_SYMBOLS = ("init_module", "cleanup_module")
KO_STEMS = ("clk-mt6899", "clk-mt6899-apmixedsys", "pinctrl-mt6899")
ARM64_MAGIC = b"ARM\x64"  # 0x644d5241 LE, offset 56
KERNEL_VA_MIN = 0xFFFF000000000000
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
MAP_RE = re.compile(r"^([0-9a-fA-F]+) ([a-zA-Z]) (\S+)$")
CONFIG_RE = re.compile(r"^(CONFIG_[A-Z0-9_]+)=(.*)$")
NOTSET_RE = re.compile(r"^# (CONFIG_[A-Z0-9_]+) is not set$")


class Cert:
    def __init__(self):
        self.errors = []
        self.info = {}

    def fail(self, msg):
        self.errors.append(msg)

    def check_file(self, label, path):
        """Regular, nao-symlink, nao-vazio. Retorna bytes ou None."""
        p = pathlib.Path(path)
        if p.is_symlink():
            self.fail(f"{label}: symlink recusado (certifique o alvo "
                      f"real): {p}")
            return None
        if not p.is_file():
            self.fail(f"{label}: inexistente ou nao-regular: {p}")
            return None
        try:
            data = p.read_bytes()
        except OSError as exc:
            self.fail(f"{label}: ilegivel: {p}: {exc}")
            return None
        if not data:
            self.fail(f"{label}: vazio: {p}")
            return None
        return data


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def check_image(cert, data, min_bytes, expect_version):
    if len(data) < 64:
        cert.fail(f"Image: {len(data)} B < header arm64 (64 B)")
        return
    if len(data) < min_bytes:
        cert.fail(f"Image: {len(data)} B < --min-image-bytes "
                  f"{min_bytes} (stub/truncado?)")
    if data[56:60] != ARM64_MAGIC:
        cert.fail(f"Image: magic offset56={data[56:60].hex()} "
                  f"!= 41524d64 (ARM\\x64)")
    image_size = int.from_bytes(data[16:24], "little")
    if image_size == 0:
        cert.fail("Image: image_size do header = 0")
    elif image_size < len(data):
        cert.fail(f"Image: image_size {image_size} < arquivo "
                  f"{len(data)} (header nao e deste Image)")
    elif image_size > len(data) + 512 * 1024 * 1024:
        cert.fail(f"Image: image_size {image_size} absurdo p/ "
                  f"arquivo de {len(data)} B")
    cert.info["image_size_header"] = image_size
    banner = b"Linux version "
    idx = data.find(banner)
    if idx < 0:
        cert.fail("Image: sem banner 'Linux version ' (stub?)")
        return
    line = data[idx:idx + 128].split(b"\x00")[0].split(b"\n")[0]
    cert.info["linux_banner"] = line.decode("ascii", "replace")
    if expect_version and not line.startswith(
            f"Linux version {expect_version}".encode()):
        cert.fail(f"Image: banner '{cert.info['linux_banner']}' nao "
                  f"comeca com 'Linux version {expect_version}'")


def check_config(cert, data):
    seen = {}
    for raw in data.decode("utf-8", "replace").splitlines():
        line = raw.strip()
        m = CONFIG_RE.match(line) or NOTSET_RE.match(line)
        if not m:
            continue
        sym = m.group(1)
        val = m.group(2) if CONFIG_RE.match(line) else "n"
        if sym in REQUIRED_CONFIG:
            if sym in seen:
                cert.fail(f".config: {sym} duplicado "
                          f"({seen[sym]!r} e {val!r})")
            seen[sym] = val
    for sym in REQUIRED_CONFIG:
        if seen.get(sym) != "y":
            cert.fail(f".config: {sym}={seen.get(sym, 'ausente')} "
                      f"(exigido =y, built-in; =m vira .ko fora "
                      f"do Image)")
    cert.info["config"] = {s: seen.get(s) for s in REQUIRED_CONFIG}


def check_system_map(cert, data):
    found = {}
    text = data.decode("utf-8", "replace")
    for lineno, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        m = MAP_RE.match(raw.strip())
        if not m:
            cert.fail(f"System.map:{lineno}: linha malformada: "
                      f"{raw[:80]!r}")
            continue
        addr, typ, name = int(m.group(1), 16), m.group(2), m.group(3)
        if name in REQUIRED_SYMBOLS or name in FORBIDDEN_SYMBOLS:
            found.setdefault(name, []).append((addr, typ))
    symbols = {}
    for name, types in REQUIRED_SYMBOLS.items():
        entries = found.get(name)
        if not entries:
            cert.fail(f"System.map: simbolo ausente: {name} "
                      f"(driver nao linkou built-in; clone "
                      f".isra/.constprop nao conta)")
            continue
        good = [(a, t) for a, t in entries
                if t in types and a >= KERNEL_VA_MIN]
        if not good:
            cert.fail(f"System.map: {name} presente mas invalido "
                      f"{entries} (exigido tipo {types}, addr "
                      f">= {KERNEL_VA_MIN:#x})")
            continue
        addr, typ = good[0]
        symbols[name] = {"addr": f"{addr:#018x}", "type": typ}
    for name in FORBIDDEN_SYMBOLS:
        if name in found:
            cert.fail(f"System.map: {name} presente (cara de "
                      f"modulo carregavel, nao vmlinux built-in)")
    cert.info["symbols"] = symbols


def check_out_dir(cert, out_dir, require_builtin=False):
    root = pathlib.Path(out_dir)
    if root.is_symlink() or not root.is_dir():
        cert.fail(f"--out-dir: nao e diretorio real: {root}")
        return
    ko_re = re.compile(r"^(" + "|".join(map(re.escape, KO_STEMS)) +
                       r")\.ko(\.(zst|xz|gz))?$")
    builtin = None
    try:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames.sort()
            for name in sorted(filenames):
                if ko_re.match(name):
                    cert.fail(f".ko proibido (built-in virou modulo): "
                              f"{pathlib.Path(dirpath) / name}")
                if name == "modules.builtin" and \
                        pathlib.Path(dirpath) == root:
                    builtin = pathlib.Path(dirpath) / name
    except OSError as exc:
        cert.fail(f"--out-dir: varredura falhou: {exc}")
        return
    if require_builtin and builtin is None:
        cert.fail("modules.builtin ausente na raiz do --out-dir "
                  "(--require-modules-builtin)")
    if require_builtin and builtin is not None:
        try:
            text = builtin.read_text(errors="replace")
        except OSError as exc:
            cert.fail(f"modules.builtin ilegivel: {exc}")
            return
        for stem in KO_STEMS:
            if not re.search(r"(^|/)" + re.escape(stem) + r"\.ko$",
                             text, re.M):
                cert.fail(f"modules.builtin: {stem}.ko ausente "
                          f"(nao consta como built-in)")


def check_sha_anchor(cert, label, digest, expected):
    if expected is None:
        return
    if not SHA_RE.match(expected):
        cert.fail(f"--expect-{label}-sha256 malformado: "
                  f"{expected!r} (64 hex minusculo)")
    elif digest != expected:
        cert.fail(f"sha256 {label}: {digest} != esperado {expected}")


def check_sha256sums(cert, manifest, digests_by_basename):
    p = pathlib.Path(manifest)
    data = cert.check_file("--sha256sums", p)
    if data is None:
        return
    entries = {}
    for lineno, raw in enumerate(
            data.decode("utf-8", "replace").splitlines(), 1):
        if not raw.strip():
            continue
        m = re.match(r"^([0-9a-f]{64}) [ *](\S.*)$", raw)
        if not m:
            cert.fail(f"--sha256sums:{lineno}: linha malformada: "
                      f"{raw[:80]!r}")
            continue
        digest, name = m.group(1), m.group(2).strip()
        base = pathlib.Path(name).name
        if base in entries:
            cert.fail(f"--sha256sums: entrada duplicada: {base}")
        entries[base] = (digest, name)
    for base, digest in digests_by_basename.items():
        if base not in entries:
            cert.fail(f"--sha256sums: nao cobre {base} "
                      f"(manifesto parcial nao certifica)")
        elif entries[base][0] != digest:
            cert.fail(f"--sha256sums: {base} {entries[base][0]} "
                      f"!= arquivo {digest}")
    for base, (digest, name) in entries.items():
        if base in digests_by_basename:
            continue
        target = p.parent / name
        blob = cert.check_file(f"--sha256sums entrada {name}", target)
        if blob is not None and sha256_hex(blob) != digest:
            cert.fail(f"--sha256sums: {name} sha nao bate")


def check_verify_cert(cert, cert_path, digests):
    p = pathlib.Path(cert_path)
    data = cert.check_file("--verify-cert", p)
    if data is None:
        return
    try:
        prev = json.loads(data.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        cert.fail(f"--verify-cert: JSON invalido: {exc}")
        return
    if not isinstance(prev, dict) or prev.get("status") != "PASS" \
            or prev.get("nao_flashable") is not True \
            or prev.get("hw") != 0 or prev.get("build_rc") != 0:
        cert.fail("--verify-cert: cert anterior nao e PASS "
                  "NAO-FLASHABLE HW=0 build_rc=0")
        return
    prev_sha = prev.get("sha256") or {}
    for label, digest in digests.items():
        if prev_sha.get(label) != digest:
            cert.fail(f"--verify-cert: sha256 {label} atual {digest} "
                      f"!= cert {prev_sha.get(label)!r} "
                      f"(artefato trocou depois do build)")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Certifica Image+System.map+.config do rodin "
                    "7.3 (NAO-FLASHABLE, HW=0, fail-closed).")
    ap.add_argument("--image", required=True)
    ap.add_argument("--system-map", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--out-dir",
                    help="raiz do build p/ varrer .ko "
                         "(default: diretorio do System.map)")
    ap.add_argument("--build-rc", required=True, type=int,
                    help="rc do make Image; so 0 certifica")
    ap.add_argument("--expect-image-sha256")
    ap.add_argument("--expect-system-map-sha256")
    ap.add_argument("--expect-config-sha256")
    ap.add_argument("--sha256sums",
                    help="manifesto sha256sum cobrindo os 3 arquivos")
    ap.add_argument("--verify-cert",
                    help="cert JSON de PASS anterior (ancora sha)")
    ap.add_argument("--require-modules-builtin", action="store_true",
                    help="exige modules.builtin listando os 3 drivers")
    ap.add_argument("--expect-linux-version",
                    help="ex.: 7.3 (prefixo do banner)")
    ap.add_argument("--min-image-bytes", type=int, default=1024 * 1024)
    ap.add_argument("--max-age-seconds", type=int,
                    help="recusa artefato mais velho que isto")
    ap.add_argument("--cert-out",
                    help="JSON do cert; so escrito em PASS, "
                         "removido no inicio se existir")
    args = ap.parse_args(argv)

    if args.min_image_bytes < 64:
        ap.error("--min-image-bytes < 64 nao faz sentido")
    if args.max_age_seconds is not None and args.max_age_seconds < 1:
        ap.error("--max-age-seconds tem que ser >= 1")

    cert = Cert()
    # R7: PASS stale nao sobrevive a um FAIL neste caminho.
    if args.cert_out and pathlib.Path(args.cert_out).exists():
        try:
            pathlib.Path(args.cert_out).unlink()
        except OSError as exc:
            print(f"FAIL cert-out antigo irremovivel: {exc}",
                  file=sys.stderr)
            return 1

    # R1: rc explicito; argparse ja recusou ausencia/nao-inteiro.
    if args.build_rc != 0:
        cert.fail(f"build-rc={args.build_rc} != 0: build falho nao "
                  f"certifica Image (stale?)")

    blobs = {}
    for label, path in (("image", args.image),
                        ("system_map", args.system_map),
                        ("config", args.config)):
        blobs[label] = cert.check_file(label, path)
    digests = {k: sha256_hex(v) for k, v in blobs.items() if v}
    sizes = {k: len(v) for k, v in blobs.items() if v}

    if blobs["image"]:
        check_image(cert, blobs["image"], args.min_image_bytes,
                    args.expect_linux_version)
    if blobs["config"]:
        check_config(cert, blobs["config"])
    if blobs["system_map"]:
        check_system_map(cert, blobs["system_map"])

    check_out_dir(cert, args.out_dir or
                  str(pathlib.Path(args.system_map).parent),
                  args.require_modules_builtin)

    anchored = bool(args.expect_image_sha256 or args.sha256sums
                    or args.verify_cert)
    if "image" in digests:
        check_sha_anchor(cert, "image", digests["image"],
                         args.expect_image_sha256)
    if "system_map" in digests:
        check_sha_anchor(cert, "system-map", digests["system_map"],
                         args.expect_system_map_sha256)
    if "config" in digests:
        check_sha_anchor(cert, "config", digests["config"],
                         args.expect_config_sha256)
    if args.sha256sums and len(digests) == 3:
        check_sha256sums(cert, args.sha256sums, {
            pathlib.Path(args.image).name: digests["image"],
            pathlib.Path(args.system_map).name: digests["system_map"],
            pathlib.Path(args.config).name: digests["config"],
        })
    if args.verify_cert and len(digests) == 3:
        check_verify_cert(cert, args.verify_cert, digests)

    if args.max_age_seconds is not None:
        now = time.time()
        mtimes = {}
        for label, path in (("image", args.image),
                            ("system_map", args.system_map),
                            ("config", args.config)):
            try:
                mtimes[label] = pathlib.Path(path).stat().st_mtime
            except OSError as exc:
                cert.fail(f"{label}: stat impossivel p/ checar "
                          f"idade (fail-closed): {exc}")
                continue
            age = now - mtimes[label]
            if age > args.max_age_seconds or age < -60:
                cert.fail(f"{label}: idade {age:.0f}s fora de "
                          f"[0,{args.max_age_seconds}]s "
                          f"(stale ou relogio?)")
        if "image" in mtimes and "system_map" in mtimes and abs(
                mtimes["image"] - mtimes["system_map"]) \
                > args.max_age_seconds:
            cert.fail("Image e System.map de builds diferentes "
                      "(mtimes divergem alem do teto)")

    if cert.errors:
        for err in cert.errors:
            print(f"FAIL {err}", file=sys.stderr)
        print(f"IMAGE_CERT_FAIL NAO-FLASHABLE HW=0 "
              f"erros={len(cert.errors)}", file=sys.stderr)
        return 1

    record = {
        "schema": 1,
        "status": "PASS",
        "nao_flashable": True,
        "hw": 0,
        "build_rc": 0,
        "anchored": anchored,
        "sha256": digests,
        "bytes": sizes,
        "config": cert.info.get("config"),
        "symbols": cert.info.get("symbols"),
        "linux_banner": cert.info.get("linux_banner"),
        "certified_at_utc": datetime.datetime.now(
            datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    if args.cert_out:
        out = pathlib.Path(args.cert_out)
        tmp = out.with_name(out.name + ".tmp")
        try:
            tmp.write_text(json.dumps(record, indent=2,
                                      sort_keys=True) + "\n")
            os.replace(tmp, out)
        except OSError as exc:
            print(f"FAIL cert-out nao gravavel: {exc}",
                  file=sys.stderr)
            return 1
    print(f"IMAGE_CERT_OK NAO-FLASHABLE HW=0 "
          f"image_sha256={digests['image']} "
          f"image_bytes={sizes['image']} "
          f"clk/pinctrl=built-in anchored={str(anchored).lower()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
