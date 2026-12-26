#!/usr/bin/env python3
"""Checker fail-closed da lane w1-73-initramfs (rodin/MT6899, kernel 7.3).

Valida um manifesto JSON de *desenho* (offline) do initramfs: builder,
formato/compressao, arquivo gerado, descoberta do root em UFS, modulos,
firmware, console e switch-root. Nao gera imagem, nao executa hardware,
nao autoriza flash e nao prova boot: campo desconhecido, tipo errado
(bool como int, "false" como string), evidencia fraca ou afirmacao sem
gate correspondente reprova. Veredito unico aceito: NAO-FLASHABLE,
com G5 sempre bloqueado. HW=0 sempre.

Uso: check_initramfs.py <manifesto.json> [...] -> exit 0 se todos passam.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w1-73-initramfs"
KERNEL = "7.3"
VERDICT = "NAO-FLASHABLE"

TOP_KEYS = {
    "lane", "kernel_target", "claimed_verdict", "flashable",
    "authorizes_flash", "executes_hardware", "initramfs", "components",
    "early_userspace", "gates", "score", "forbidden_actions",
}
INITRAMFS_KEYS = {
    "soc", "device", "builder", "builder_status", "format",
    "compression", "compression_status", "archive_sha256",
    "archive_size_bytes", "entry_count", "kernel_modules_status",
    "root_device", "root_device_status", "root_fstype",
    "root_fstype_status",
}
COMPONENTS = ("console", "ufs-storage", "block-discovery",
              "root-filesystem", "modules-load", "firmware-load",
              "switch-root")
COMPONENT_KEYS = {"status", "evidence"}
EARLY_KEYS = {"init", "status", "evidence"}
GATE_KEYS = {"id", "name", "status", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "sha256", "rc"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

GATE_NAMES = {
    "G0": "inventory",
    "G1": "format-builder-compression",
    "G2": "storage-root-discovery",
    "G3": "modules-firmware",
    "G4": "console-switch-root",
    "G5": "flash-authorization",
}
# Componentes que cada gate cobre (afirmacao <-> gate, dois sentidos).
GATE_COMPONENTS = {
    "G2": ("ufs-storage", "block-discovery", "root-filesystem"),
    "G3": ("modules-load", "firmware-load"),
    "G4": ("console", "switch-root"),
}
FORBIDDEN = {"flash", "reboot", "ufs-write", "gpt-write", "dl0-playback"}

STATUS = {"unknown", "blocked", "verified-offline"}
GATE_STATUS = {"pending", "blocked", "pass-offline"}
EVIDENCE_KINDS = {"doc", "dts", "header", "primary-source", "log", "test"}
HASH_KINDS = {"dts", "header", "primary-source"}
BUILDERS = {"undecided", "mkinitcpio", "dracut", "busybox-manual"}
# Init coerente com cada builder (early userspace definido nao pode
# contradizer o builder escolhido).
BUILDER_INITS = {
    "mkinitcpio": {"mkinitcpio-init"},
    "dracut": {"dracut-init", "systemd"},
    "busybox-manual": {"busybox-init"},
}
INITS = {"undecided", "busybox-init", "mkinitcpio-init", "dracut-init",
         "systemd"}
COMPRESSIONS = {"unknown", "none", "gzip", "xz", "zstd", "lz4"}
MODULES_STATUS = {"unknown", "builtin-only", "modules-included",
                  "modules-missing"}
ROOT_FSTYPES = {"unknown", "ext4", "f2fs", "erofs"}

SHA_RE = re.compile(r"^[0-9a-f]{64}$")
# Root so por identificador estavel; /dev/sdXN e by-name inventado reprovam.
ROOT_RE = re.compile(
    r"^(PARTUUID|UUID)=[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}"
    r"-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
    r"|^LABEL=[A-Za-z0-9._-]{1,64}$")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
LEAK_RE = re.compile(
    r"(/home/|/Users/|\.env\b|token|secret|password|passwd|api[_-]?key"
    r"|\.pyc\b|BEGIN [A-Z ]*PRIVATE KEY)", re.IGNORECASE)
# Cabecalho cpio newc tem 110 bytes por entrada: arquivo menor que isso
# por entrada e fisicamente impossivel.
CPIO_NEWC_HEADER = 110


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_str(v):
    return isinstance(v, str) and v != "" and v == v.strip()


def _scan_strings(obj, path, errs):
    if isinstance(obj, str):
        if IP_RE.search(obj):
            errs.append(f"{path}: IP literal proibido")
        if LEAK_RE.search(obj):
            errs.append(f"{path}: vazamento (home/segredo/.pyc) proibido")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _scan_strings(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_strings(v, f"{path}[{i}]", errs)


def _check_evidence(ev, path, errs, require_hash=False):
    """Retorna True se a lista tem >=1 evidencia forte (rc=0)."""
    if not isinstance(ev, list):
        errs.append(f"{path}: evidence deve ser lista")
        return False
    strong = False
    for i, item in enumerate(ev):
        p = f"{path}[{i}]"
        if not isinstance(item, dict) or set(item) != EVIDENCE_KEYS:
            errs.append(f"{p}: chaves exatas {sorted(EVIDENCE_KEYS)}")
            continue
        if item["kind"] not in EVIDENCE_KINDS:
            errs.append(f"{p}.kind: fora do enum {sorted(EVIDENCE_KINDS)}")
        ref = item["ref"]
        if not _is_str(ref) or ref.startswith("/") or ".." in ref.split("/"):
            errs.append(f"{p}.ref: caminho relativo limpo obrigatorio")
        sha = item["sha256"]
        if sha is not None and not (isinstance(sha, str) and SHA_RE.match(sha)):
            errs.append(f"{p}.sha256: 64 hex minusculos ou null")
        if item["kind"] in HASH_KINDS and sha is None:
            errs.append(f"{p}.sha256: obrigatorio p/ kind={item['kind']}")
        if require_hash and sha is None:
            errs.append(f"{p}.sha256: obrigatorio p/ sustentar verificado")
        rc = item["rc"]
        if not _is_int(rc) or rc < 0:
            errs.append(f"{p}.rc: int >= 0 (bool nao vale)")
        elif rc == 0 and (sha is not None or not require_hash):
            strong = True
    return strong


def validate(m):
    """Retorna lista de erros; vazia = PASS (desenho, NAO-FLASHABLE)."""
    errs = []
    if not isinstance(m, dict):
        return ["manifesto: objeto JSON obrigatorio"]
    if set(m) != TOP_KEYS:
        errs.append(f"topo: chaves exatas {sorted(TOP_KEYS)}")
        if not TOP_KEYS.issubset(m):
            return errs
    _scan_strings(m, "$", errs)

    if m.get("lane") != LANE:
        errs.append(f"lane: deve ser {LANE!r}")
    if m.get("kernel_target") != KERNEL:
        errs.append(f"kernel_target: deve ser {KERNEL!r}")
    if m.get("claimed_verdict") != VERDICT:
        errs.append(f"claimed_verdict: unico aceito {VERDICT!r}")
    for flag in ("flashable", "authorizes_flash", "executes_hardware"):
        if m.get(flag) is not False:
            errs.append(f"{flag}: deve ser false (bool, nao string/int)")

    # ---- Initramfs -------------------------------------------------------
    ir = m.get("initramfs")
    if not isinstance(ir, dict) or set(ir) != INITRAMFS_KEYS:
        errs.append(f"initramfs: chaves exatas {sorted(INITRAMFS_KEYS)}")
        ir = ir if isinstance(ir, dict) else {}
    if ir.get("soc") != "MT6899":
        errs.append("initramfs.soc: deve ser 'MT6899'")
    if ir.get("device") != "rodin":
        errs.append("initramfs.device: deve ser 'rodin'")

    builder = ir.get("builder")
    builder_status = ir.get("builder_status")
    if builder not in BUILDERS:
        errs.append(f"initramfs.builder: enum {sorted(BUILDERS)}")
    if builder_status not in ("unverified", "verified-offline"):
        errs.append("initramfs.builder_status: enum unverified/verified-offline")
    if builder == "undecided" and builder_status == "verified-offline":
        errs.append("initramfs: builder verificado exige builder definido")

    fmt = ir.get("format")
    if fmt not in ("unknown", "cpio-newc"):
        errs.append("initramfs.format: enum unknown/cpio-newc (initrd ext2 nao vale)")
    compression = ir.get("compression")
    compression_status = ir.get("compression_status")
    if compression not in COMPRESSIONS:
        errs.append(f"initramfs.compression: enum {sorted(COMPRESSIONS)}")
    if compression_status not in ("unverified", "verified-offline"):
        errs.append("initramfs.compression_status: enum unverified/verified-offline")
    if compression == "unknown" and compression_status == "verified-offline":
        errs.append("initramfs: compressao verificada exige algoritmo definido")
    if compression_status == "verified-offline" and fmt != "cpio-newc":
        errs.append("initramfs: compressao verificada exige format cpio-newc")

    # Arquivo gerado: ou tudo null (nada gerado), ou trio completo e
    # sustentado por builder+compressao verificados. Hash solto inventado
    # sem builder verificado reprova.
    sha = ir.get("archive_sha256")
    size = ir.get("archive_size_bytes")
    entries = ir.get("entry_count")
    archive_fields = (sha is not None, size is not None, entries is not None)
    archive_present = all(archive_fields)
    if any(archive_fields) and not archive_present:
        errs.append("initramfs.archive_*: sha256/size/entry_count juntos ou todos null")
    if sha is not None and not (isinstance(sha, str) and SHA_RE.match(sha)):
        errs.append("initramfs.archive_sha256: 64 hex minusculos ou null")
    for name, v in (("archive_size_bytes", size), ("entry_count", entries)):
        if v is not None and not (_is_int(v) and v > 0):
            errs.append(f"initramfs.{name}: null ou int > 0 (bool nao vale)")
    if archive_present:
        if builder_status != "verified-offline" \
                or compression_status != "verified-offline":
            errs.append("initramfs.archive_*: arquivo afirmado exige builder e "
                        "compressao verificados")
        if _is_int(size) and _is_int(entries) \
                and size < entries * CPIO_NEWC_HEADER:
            errs.append("initramfs.archive_*: tamanho impossivel p/ cpio newc "
                        f"({CPIO_NEWC_HEADER} B/entrada)")

    modules_status = ir.get("kernel_modules_status")
    if modules_status not in MODULES_STATUS:
        errs.append(f"initramfs.kernel_modules_status: enum {sorted(MODULES_STATUS)}")

    root_device = ir.get("root_device")
    root_device_status = ir.get("root_device_status")
    if root_device_status not in ("unverified", "verified-primary-source"):
        errs.append("initramfs.root_device_status: enum "
                    "unverified/verified-primary-source")
    if root_device is not None and not (
            isinstance(root_device, str) and ROOT_RE.match(root_device)):
        errs.append("initramfs.root_device: null ou PARTUUID=/UUID=/LABEL= "
                    "estavel (/dev/* inventado nao vale)")
    if root_device is not None and root_device_status != "verified-primary-source":
        errs.append("initramfs.root_device: afirmado sem fonte primaria verificada")
    if root_device_status == "verified-primary-source" and root_device is None:
        errs.append("initramfs.root_device: verificado exige identificador")

    root_fstype = ir.get("root_fstype")
    root_fstype_status = ir.get("root_fstype_status")
    if root_fstype not in ROOT_FSTYPES:
        errs.append(f"initramfs.root_fstype: enum {sorted(ROOT_FSTYPES)}")
    if root_fstype_status not in ("unverified", "verified-primary-source"):
        errs.append("initramfs.root_fstype_status: enum "
                    "unverified/verified-primary-source")
    if root_fstype not in (None, "unknown") \
            and root_fstype_status != "verified-primary-source":
        errs.append("initramfs.root_fstype: afirmado sem fonte primaria verificada")
    if root_fstype_status == "verified-primary-source" \
            and root_fstype in (None, "unknown"):
        errs.append("initramfs.root_fstype: verificado exige fstype definido")

    # ---- Componentes ------------------------------------------------------
    comps = m.get("components")
    if not isinstance(comps, dict) or set(comps) != set(COMPONENTS):
        errs.append(f"components: exatos {list(COMPONENTS)}")
        comps = comps if isinstance(comps, dict) else {}
    verified_comps = 0
    for name in COMPONENTS:
        c = comps.get(name)
        if not isinstance(c, dict) or set(c) != COMPONENT_KEYS:
            errs.append(f"components.{name}: chaves exatas {sorted(COMPONENT_KEYS)}")
            continue
        if c["status"] not in STATUS:
            errs.append(f"components.{name}.status: enum {sorted(STATUS)}")
        strong = _check_evidence(
            c["evidence"], f"components.{name}.evidence", errs,
            require_hash=(c["status"] == "verified-offline"))
        if c["status"] == "verified-offline":
            verified_comps += 1
            if not strong:
                errs.append(f"components.{name}: verificado exige evidencia "
                            "rc=0 com hash")

    def comp_verified(name):
        c = comps.get(name)
        return isinstance(c, dict) and c.get("status") == "verified-offline"

    # Modulos: incluido no arquivo exige componente verificado; faltando
    # nao pode coexistir com modules-load verificado.
    if modules_status == "modules-included" and not comp_verified("modules-load"):
        errs.append("initramfs: modules-included exige modules-load verificado")
    if modules_status == "modules-missing" and comp_verified("modules-load"):
        errs.append("initramfs: modules-missing contradiz modules-load verificado")
    if modules_status == "modules-included" and archive_present \
            and _is_int(entries) and entries < 5:
        errs.append("initramfs: modules-included com arquivo de <5 entradas "
                    "e implausivel")

    # ---- Early userspace ----------------------------------------------------
    early = m.get("early_userspace")
    if not isinstance(early, dict) or set(early) != EARLY_KEYS:
        errs.append(f"early_userspace: chaves exatas {sorted(EARLY_KEYS)}")
        early = early if isinstance(early, dict) else {}
    if early.get("init") not in INITS:
        errs.append(f"early_userspace.init: enum {sorted(INITS)}")
    if early.get("status") not in STATUS:
        errs.append(f"early_userspace.status: enum {sorted(STATUS)}")
    if early.get("init") == "undecided" \
            and early.get("status") == "verified-offline":
        errs.append("early_userspace: verificado exige init definido")
    if builder in BUILDER_INITS and early.get("init") not in (None, "undecided") \
            and early.get("init") not in BUILDER_INITS[builder]:
        errs.append(f"early_userspace.init: {early.get('init')!r} incompativel "
                    f"com builder {builder!r}")
    early_strong = _check_evidence(
        early.get("evidence"), "early_userspace.evidence", errs,
        require_hash=(early.get("status") == "verified-offline")) \
        if "evidence" in early else False
    if early.get("status") == "verified-offline" and not early_strong:
        errs.append("early_userspace: verificado exige evidencia rc=0 com hash")

    # ---- Gates G0-G5 ---------------------------------------------------------
    gates = m.get("gates")
    gate_status = {}
    if not isinstance(gates, list) or len(gates) != 6:
        errs.append("gates: lista com exatamente G0..G5")
        gates = gates if isinstance(gates, list) else []
    for i, g in enumerate(gates):
        gid = f"G{i}"
        if not isinstance(g, dict) or set(g) != GATE_KEYS:
            errs.append(f"gates[{i}]: chaves exatas {sorted(GATE_KEYS)}")
            continue
        if g["id"] != gid or g["name"] != GATE_NAMES[gid]:
            errs.append(f"gates[{i}]: deve ser {gid}/{GATE_NAMES[gid]} (ordem fixa)")
        if g["status"] not in GATE_STATUS:
            errs.append(f"gates[{i}].status: enum {sorted(GATE_STATUS)}")
        gate_status[gid] = g["status"]
        strong = _check_evidence(g["evidence"], f"gates[{i}].evidence", errs)
        if g["status"] == "pass-offline" and not strong:
            errs.append(f"{gid}: pass-offline exige evidencia rc=0")
    if gate_status.get("G5") != "blocked":
        errs.append("G5: flash-authorization sempre blocked nesta lane")
    for i in range(1, 5):
        if gate_status.get(f"G{i}") == "pass-offline":
            for j in range(i):
                if gate_status.get(f"G{j}") != "pass-offline":
                    errs.append(f"G{i}: pass sem G{j} pass (gate pulado)")

    # Cruzamento afirmacao <-> gate (nos dois sentidos).
    g1_ready = (builder_status == "verified-offline" and fmt == "cpio-newc"
                and compression_status == "verified-offline"
                and archive_present)
    if (builder_status == "verified-offline"
            or compression_status == "verified-offline" or archive_present) \
            and gate_status.get("G1") != "pass-offline":
        errs.append("builder/compressao/arquivo verificado exige G1 pass-offline")
    if gate_status.get("G1") == "pass-offline" and not g1_ready:
        errs.append("G1 pass exige builder verificado + cpio-newc + compressao "
                    "verificada + arquivo (sha/size/entradas)")

    g2_ready = (all(comp_verified(n) for n in GATE_COMPONENTS["G2"])
                and root_device_status == "verified-primary-source"
                and root_fstype_status == "verified-primary-source")
    for name in GATE_COMPONENTS["G2"]:
        if comp_verified(name) and gate_status.get("G2") != "pass-offline":
            errs.append(f"components.{name} verificado exige G2 pass-offline")
    if (root_device_status == "verified-primary-source"
            or root_fstype_status == "verified-primary-source") \
            and gate_status.get("G2") != "pass-offline":
        errs.append("root_device/root_fstype verificado exige G2 pass-offline")
    if gate_status.get("G2") == "pass-offline" and not g2_ready:
        errs.append("G2 pass exige ufs-storage/block-discovery/root-filesystem "
                    "verificados + root_device e root_fstype em fonte primaria")

    g3_ready = (all(comp_verified(n) for n in GATE_COMPONENTS["G3"])
                and modules_status in ("builtin-only", "modules-included"))
    for name in GATE_COMPONENTS["G3"]:
        if comp_verified(name) and gate_status.get("G3") != "pass-offline":
            errs.append(f"components.{name} verificado exige G3 pass-offline")
    if modules_status in ("builtin-only", "modules-included") \
            and gate_status.get("G3") != "pass-offline":
        errs.append("kernel_modules_status afirmado exige G3 pass-offline")
    if gate_status.get("G3") == "pass-offline" and not g3_ready:
        errs.append("G3 pass exige modules-load/firmware-load verificados + "
                    "modulos builtin-only ou modules-included")

    g4_ready = (all(comp_verified(n) for n in GATE_COMPONENTS["G4"])
                and early.get("status") == "verified-offline")
    for name in GATE_COMPONENTS["G4"]:
        if comp_verified(name) and gate_status.get("G4") != "pass-offline":
            errs.append(f"components.{name} verificado exige G4 pass-offline")
    if early.get("status") == "verified-offline" \
            and gate_status.get("G4") != "pass-offline":
        errs.append("early_userspace verificado exige G4 pass-offline")
    if gate_status.get("G4") == "pass-offline" and not g4_ready:
        errs.append("G4 pass exige console/switch-root + early_userspace "
                    "verificados")
    # Switch-root sem root conhecido e impossivel, mesmo fora do G4.
    if comp_verified("switch-root") \
            and root_device_status != "verified-primary-source":
        errs.append("components.switch-root verificado sem root_device "
                    "verificado em fonte primaria")

    # ---- Score / travas -------------------------------------------------------
    score = m.get("score")
    if not isinstance(score, dict) or set(score) != SCORE_KEYS:
        errs.append(f"score: chaves exatas {sorted(SCORE_KEYS)}")
        score = score if isinstance(score, dict) else {}
    off, hw = score.get("offline_percent"), score.get("hw_percent")
    if not _is_int(off) or not 0 <= off <= 100:
        errs.append("score.offline_percent: int 0..100 (bool nao vale)")
    if not _is_int(hw) or hw != 0:
        errs.append("score.hw_percent: 0 nesta lane (sem prova de hardware)")
    pass_gates = sum(1 for i in range(5)
                     if gate_status.get(f"G{i}") == "pass-offline")
    # Formula documentada: componentes valem 60, gates G0-G4 valem 40.
    expected = round(verified_comps / len(COMPONENTS) * 60
                     + pass_gates / 5 * 40)
    if _is_int(off) and off != expected:
        errs.append(f"score.offline_percent: esperado {expected} pela formula, "
                    f"veio {off}")

    forb = m.get("forbidden_actions")
    if not isinstance(forb, list) or set(forb) != FORBIDDEN \
            or len(forb) != len(FORBIDDEN):
        errs.append(f"forbidden_actions: conjunto exato {sorted(FORBIDDEN)}")

    return errs


# Alias no padrao das lanes irmas.
check = validate


def main(argv):
    if len(argv) < 2:
        print("uso: check_initramfs.py <manifesto.json> [...]", file=sys.stderr)
        return 2
    rc = 0
    for arg in argv[1:]:
        try:
            data = json.loads(Path(arg).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            print(f"FAIL {arg}: ilegivel/invalido ({exc.__class__.__name__})")
            rc = 1
            continue
        errs = validate(data)
        if errs:
            rc = 1
            print(f"FAIL {arg}")
            for e in errs:
                print(f"  - {e}")
        else:
            print(f"PASS {arg} ({VERDICT})")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
