"""w13-73-qemu13: spec fechada do workflow honesto minimo (desenho).

Eixo NOVO vs w1 (manifesto/log), w3 (gate DT) e w8 (auditoria de YAML
existente): aqui nada e auditado nem executado. Uma spec fechada e
validada fail-closed e dela se GERA deterministicamente o workflow
minimo. Sem spec valida nao ha YAML; sem YAML gerado nao ha PASS.
NAO-FLASHABLE, HW=0, authorizes=false em todo veredito.
"""
import json
import re

LANE = "w13-73-qemu13"
SENTINEL = "W13-73-QEMU13-OK"
MAX_SPEC_BYTES = 16384
FLASHABLE = {"boot.img", "vbmeta.img", "vendor_boot.img", "super.img",
             "dtbo.img", "init_boot.img", "recovery.img", "preloader.bin"}
CPUS = {"cortex-a53", "cortex-a57", "cortex-a72", "max"}  # host: sem sentido em TCG cross
RUNNERS = {"ubuntu-24.04"}  # latest/self-hosted: superficie nao-deterministica
KERNEL_BASENAMES = {"Image", "Image.gz"}
INITRD_BASENAMES = {"initramfs.cpio.gz", "initramfs.cpio", "initrd.cpio.gz"}
PATH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
FORBIDDEN_TOKENS = ("fastboot", "mtkclient", "/dev/", "dd if=", "secrets.",
                    "${{", "|| true", "continue-on-error", "accel=kvm",
                    "rodin", "mt6899")
KEYS = {"marker", "flashable", "authorizes", "hw_proof_percent", "lane",
        "kernel_version", "trigger", "permissions", "runner",
        "job_timeout_minutes", "timeout_s", "cpu", "memory_mib", "smp",
        "kernel_path", "initrd_path", "sha256_path", "sentinel"}


class Reject(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


def _int(spec, key, lo, hi, code):
    v = spec[key]
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise Reject(code, f"{key}={v!r} fora de [{lo},{hi}] ou nao-int")
    return v


def _path(spec, key, basenames, code):
    v = spec[key]
    if not isinstance(v, str) or not PATH_RE.match(v) or "//" in v:
        raise Reject(code, f"{key}={v!r} nao e caminho relativo seguro")
    parts = v.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise Reject(code, f"{key} contem componente proibido")
    base = parts[-1]
    if base in FLASHABLE:
        raise Reject("FLASHABLE_ARTIFACT", base)
    if basenames is not None and base not in basenames:
        raise Reject(code, f"basename {base!r} fora da allowlist")
    return v


def validate_spec(spec):
    """Retorna spec normalizada ou levanta Reject (fail-closed)."""
    if not isinstance(spec, dict):
        raise Reject("SPEC_NOT_OBJECT")
    extra, missing = set(spec) - KEYS, KEYS - set(spec)
    if extra:  # inclui extra_qemu_args/steps/env/inputs: desenho e fechado
        raise Reject("UNKNOWN_KEY", ",".join(sorted(extra)))
    if missing:
        raise Reject("MISSING_KEY", ",".join(sorted(missing)))
    blob = json.dumps(spec, sort_keys=True).lower()
    for tok in FORBIDDEN_TOKENS:
        if tok in blob:
            raise Reject("FORBIDDEN_TOKEN", tok)
    if spec["marker"] != "NAO-FLASHABLE":
        raise Reject("MARKER_MISSING")
    if spec["flashable"] is not False:  # "false"/0 nao contam
        raise Reject("FLASHABLE_NOT_FALSE")
    if spec["authorizes"] is not False:
        raise Reject("AUTHORIZES_NOT_FALSE")
    if isinstance(spec["hw_proof_percent"], bool) or spec["hw_proof_percent"] != 0:
        raise Reject("HW_NOT_ZERO")
    if spec["lane"] != LANE:
        raise Reject("LANE_MISMATCH")
    if spec["kernel_version"] != "7.3":
        raise Reject("KERNEL_VERSION_MISMATCH")
    # Minimo honesto: so manual. push/PR/schedule sem artefato provado no
    # repo viraria vermelho cronico (convite ao ||true) ou verde falso.
    if spec["trigger"] != "workflow_dispatch":
        raise Reject("TRIGGER_NOT_MINIMAL", repr(spec["trigger"]))
    if spec["permissions"] != {"contents": "read"}:
        raise Reject("PERMISSIONS_NOT_READ_ONLY", repr(spec["permissions"]))
    if spec["runner"] not in RUNNERS:
        raise Reject("RUNNER_NOT_ALLOWLISTED", repr(spec["runner"]))
    if spec["cpu"] not in CPUS:
        raise Reject("CPU_NOT_ALLOWLISTED", repr(spec["cpu"]))
    if spec["sentinel"] != SENTINEL:
        raise Reject("SENTINEL_MISMATCH", repr(spec["sentinel"]))
    timeout_s = _int(spec, "timeout_s", 1, 60, "TIMEOUT_OUT_OF_RANGE")
    job_min = _int(spec, "job_timeout_minutes", 3, 5, "JOB_TIMEOUT_OUT_OF_RANGE")
    if job_min * 60 < timeout_s + 120:  # checkout+apt+smoke cabem no job
        raise Reject("JOB_TIMEOUT_NO_HEADROOM")
    mem = _int(spec, "memory_mib", 256, 4096, "MEMORY_OUT_OF_RANGE")
    if mem % 128:
        raise Reject("MEMORY_NOT_MULTIPLE_128")
    _int(spec, "smp", 1, 8, "SMP_OUT_OF_RANGE")
    _path(spec, "kernel_path", KERNEL_BASENAMES, "KERNEL_PATH_INVALID")
    _path(spec, "initrd_path", INITRD_BASENAMES, "INITRD_PATH_INVALID")
    sha = _path(spec, "sha256_path", None, "SHA256_PATH_INVALID")
    if not (sha.split("/")[-1] == "SHA256SUMS" or sha.endswith(".sha256")):
        raise Reject("SHA256_PATH_INVALID", sha)
    return dict(spec)


def load_spec_bytes(raw):
    if not raw or len(raw) > MAX_SPEC_BYTES:
        raise Reject("SPEC_EMPTY_OR_TOO_BIG", str(len(raw)))
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Reject("SPEC_NOT_UTF8")
    if "\x00" in text:
        raise Reject("SPEC_BINARY")

    def no_dupes(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise Reject("DUPLICATE_KEY", k)
            obj[k] = v
        return obj

    try:
        spec = json.loads(text, object_pairs_hook=no_dupes)
    except Reject:
        raise
    except (ValueError, RecursionError):
        raise Reject("SPEC_NOT_JSON")
    return validate_spec(spec)


def load_spec_file(path):
    with open(path, "rb") as fh:
        return load_spec_bytes(fh.read())
