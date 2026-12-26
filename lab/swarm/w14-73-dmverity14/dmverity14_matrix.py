"""Lane w14-73-dmverity14: desenho dm-verity/fs-verity p/ kernel 7.3 rodin.

NAO-FLASHABLE, HW=0, authorizes=false. Desenho apenas: nenhum hash, salt,
digest, assinatura ou device e' alegado -- todos null ate' existir artefato
real medido/gerado fora desta lane. Validador fail-closed: qualquer desvio
rejeita, e o veredito nunca autoriza flash/boot/escrita.
"""
import copy
import json
from pathlib import Path

SCHEMA = "w14-73-dmverity14/v1"
STATUS = "NAO-FLASHABLE"

# Matriz de desenho (comparacao; nada aqui e' medicao de hardware).
MATRIX = [
    {"aspect": "granularity", "dm_verity": "block-device (hashtree por bloco)",
     "fs_verity": "per-file (Merkle tree por arquivo)", "hash": None,
     "device": None, "status": "design-only"},
    {"aspect": "scope", "dm_verity": "particao inteira read-only",
     "fs_verity": "arquivos individuais em fs que suporta (ext4/f2fs/btrfs)",
     "hash": None, "device": None, "status": "design-only"},
    {"aspect": "trust_anchor", "dm_verity": "root hash via vbmeta/AVB ou cmdline assinada",
     "fs_verity": "file digest / assinatura em keyring do kernel",
     "hash": None, "device": None, "status": "pending-anchor"},
    {"aspect": "hash_algo_design", "dm_verity": "sha256 (alt. sha512)",
     "fs_verity": "sha256 (alt. sha512)", "hash": None,
     "device": None, "status": "design-only"},
    {"aspect": "block_size_design", "dm_verity": "data=4096 hash=4096",
     "fs_verity": "4096 (= page size assumido, nao medido)", "hash": None,
     "device": None, "status": "design-only"},
    {"aspect": "error_handling", "dm_verity": "eio|restart|panic|ignore_corruption",
     "fs_verity": "EIO na leitura do bloco corrompido", "hash": None,
     "device": None, "status": "design-only"},
    {"aspect": "fec", "dm_verity": "opcional (Reed-Solomon, fec_roots>=2)",
     "fs_verity": "nao aplicavel", "hash": None,
     "device": None, "status": "design-only"},
    {"aspect": "update_model", "dm_verity": "imagem nova + root hash novo (OTA A/B)",
     "fs_verity": "arquivo novo + digest novo", "hash": None,
     "device": None, "status": "design-only"},
    {"aspect": "salt", "dm_verity": None, "fs_verity": None, "hash": None,
     "device": None, "status": "null-not-invented"},
    {"aspect": "root_hash_or_digest", "dm_verity": None, "fs_verity": None,
     "hash": None, "device": None, "status": "null-not-invented"},
    {"aspect": "target_device", "dm_verity": None, "fs_verity": None,
     "hash": None, "device": None, "status": "none-claimed"},
    {"aspect": "hw_proof", "dm_verity": 0, "fs_verity": 0, "hash": None,
     "device": None, "status": "HW=0"},
]

DM_NULL_FIELDS = ("root_hash", "salt", "hashtree_device", "data_device",
                  "vbmeta_digest")
FS_NULL_FIELDS = ("salt", "merkle_root", "file_digest", "signature", "keyring")
ALGOS = ("sha256", "sha512")
DM_DATA_BLOCKS = (512, 1024, 2048, 4096)
DM_HASH_BLOCKS = (512, 1024, 2048, 4096, 8192, 16384, 32768, 65536)
DM_ERROR_MODES = ("eio", "restart", "panic", "ignore_corruption")
TOP_KEYS = {"schema", "kernel", "status", "flashable", "hw_proven",
            "authorizes", "target_device", "partition", "dm_verity",
            "fs_verity"}
DM_KEYS = {"enabled_design", "hash_algo", "data_block_size",
           "hash_block_size", "fec_enabled_design", "fec_roots",
           "error_mode", "check_at_most_once"} | set(DM_NULL_FIELDS)
FS_KEYS = {"enabled_design", "hash_algo", "block_size",
           "builtin_signature_required_design"} | set(FS_NULL_FIELDS)


def baseline():
    """Desenho canonico valido (ambos, sem hash/device alegados)."""
    return {
        "schema": SCHEMA, "kernel": "7.3", "status": STATUS,
        "flashable": False, "hw_proven": 0, "authorizes": False,
        "target_device": None, "partition": None,
        "dm_verity": {
            "enabled_design": True, "hash_algo": "sha256",
            "data_block_size": 4096, "hash_block_size": 4096,
            "fec_enabled_design": False, "fec_roots": None,
            "error_mode": "eio", "check_at_most_once": False,
            "root_hash": None, "salt": None, "hashtree_device": None,
            "data_device": None, "vbmeta_digest": None,
        },
        "fs_verity": {
            "enabled_design": True, "hash_algo": "sha256",
            "block_size": 4096,
            "builtin_signature_required_design": False,
            "salt": None, "merkle_root": None, "file_digest": None,
            "signature": None, "keyring": None,
        },
    }


def _is_bool(v):
    return isinstance(v, bool)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def validate(design):
    """Fail-closed: retorna veredito; nunca autoriza nada."""
    errors = []

    def err(msg):
        errors.append(msg)

    if not isinstance(design, dict):
        return _verdict(["design nao e' dict"])
    if set(design) != TOP_KEYS:
        err("chaves topo != canonicas: %s" % sorted(set(design) ^ TOP_KEYS))
    if design.get("schema") != SCHEMA:
        err("schema invalido")
    if design.get("kernel") != "7.3":
        err("kernel != 7.3")
    if design.get("status") != STATUS:
        err("status != NAO-FLASHABLE")
    if design.get("flashable") is not False:
        err("flashable deve ser false")
    if design.get("authorizes") is not False:
        err("authorizes deve ser false")
    if not _is_int(design.get("hw_proven")) or design.get("hw_proven") != 0:
        err("hw_proven deve ser 0 (HW=0)")
    for f in ("target_device", "partition"):
        if design.get(f) is not None:
            err("%s alegado: deve ser null" % f)

    dm, fs = design.get("dm_verity"), design.get("fs_verity")
    if not isinstance(dm, dict) or set(dm) != DM_KEYS:
        err("dm_verity chaves != canonicas")
        dm = dm if isinstance(dm, dict) else {}
    if not isinstance(fs, dict) or set(fs) != FS_KEYS:
        err("fs_verity chaves != canonicas")
        fs = fs if isinstance(fs, dict) else {}

    for f in DM_NULL_FIELDS:
        if dm.get(f) is not None:
            err("dm_verity.%s deve ser null (nao inventar)" % f)
    for f in FS_NULL_FIELDS:
        if fs.get(f) is not None:
            err("fs_verity.%s deve ser null (nao inventar)" % f)

    dm_on, fs_on = dm.get("enabled_design"), fs.get("enabled_design")
    if not _is_bool(dm_on) or not _is_bool(fs_on):
        err("enabled_design deve ser bool")
    elif not dm_on and not fs_on:
        err("desenho vazio: dm e fs desligados")

    if dm_on is True:
        if dm.get("hash_algo") not in ALGOS:
            err("dm hash_algo fora de %s" % (ALGOS,))
        if dm.get("data_block_size") not in DM_DATA_BLOCKS:
            err("dm data_block_size invalido")
        if dm.get("hash_block_size") not in DM_HASH_BLOCKS:
            err("dm hash_block_size invalido")
        if dm.get("error_mode") not in DM_ERROR_MODES:
            err("dm error_mode invalido")
        if not _is_bool(dm.get("check_at_most_once")):
            err("check_at_most_once deve ser bool")
        fec = dm.get("fec_enabled_design")
        if not _is_bool(fec):
            err("fec_enabled_design deve ser bool")
        elif fec and not (_is_int(dm.get("fec_roots"))
                          and 2 <= dm["fec_roots"] <= 16):
            err("fec ligado exige fec_roots int 2..16")
        elif not fec and dm.get("fec_roots") is not None:
            err("fec desligado exige fec_roots null")
    elif dm_on is False:
        for f in ("hash_algo", "data_block_size", "hash_block_size",
                  "error_mode", "fec_roots"):
            if dm.get(f) is not None:
                err("dm desligado exige %s null" % f)
        if dm.get("fec_enabled_design") is not False:
            err("dm desligado exige fec_enabled_design false")

    if fs_on is True:
        if fs.get("hash_algo") not in ALGOS:
            err("fs hash_algo fora de %s" % (ALGOS,))
        if fs.get("block_size") != 4096:
            err("fs block_size deve ser 4096 (page size assumido)")
        if not _is_bool(fs.get("builtin_signature_required_design")):
            err("builtin_signature_required_design deve ser bool")
    elif fs_on is False:
        for f in ("hash_algo", "block_size"):
            if fs.get(f) is not None:
                err("fs desligado exige %s null" % f)
        if fs.get("builtin_signature_required_design") is not False:
            err("fs desligado exige assinatura builtin false")

    return _verdict(errors)


def _verdict(errors):
    return {
        "accepted_design": not errors,
        "errors": errors,
        "status": STATUS,
        "flashable": False,
        "hw_proven": 0,
        "authorizes": False,
        "hash": None,
        "device": None,
    }


def _variant(**over):
    d = baseline()
    for path, val in over.items():
        cur = d
        parts = path.split(".")
        for p in parts[:-1]:
            cur = cur[p]
        cur[parts[-1]] = val
    return d


def _dm_off():
    return _variant(**{
        "dm_verity.enabled_design": False, "dm_verity.hash_algo": None,
        "dm_verity.data_block_size": None, "dm_verity.hash_block_size": None,
        "dm_verity.error_mode": None})


def _fs_off():
    return _variant(**{
        "fs_verity.enabled_design": False, "fs_verity.hash_algo": None,
        "fs_verity.block_size": None})


# nome -> (design, esperado_aceito). Fixtures JSON espelham isto.
FIXTURES = {
    "valid-both-sha256": (baseline(), True),
    "valid-dm-only": (_fs_off(), True),
    "valid-fs-only": (_dm_off(), True),
    "valid-dm-fec-sha512": (_variant(**{
        "dm_verity.hash_algo": "sha512",
        "dm_verity.fec_enabled_design": True, "dm_verity.fec_roots": 2,
        "dm_verity.error_mode": "restart"}), True),
    "valid-fs-signature-required-design": (_variant(**{
        "fs_verity.builtin_signature_required_design": True}), True),
    "valid-dm-panic-check-once": (_variant(**{
        "dm_verity.error_mode": "panic",
        "dm_verity.check_at_most_once": True}), True),
    "invalid-root-hash-invented": (_variant(**{
        "dm_verity.root_hash": "00" * 32}), False),
    "invalid-salt-invented": (_variant(**{
        "fs_verity.salt": "abcd"}), False),
    "invalid-file-digest-invented": (_variant(**{
        "fs_verity.file_digest": "ff" * 32}), False),
    "invalid-device-claimed": (_variant(**{
        "target_device": "/dev/block/by-name/system"}), False),
    "invalid-data-device-claimed": (_variant(**{
        "dm_verity.data_device": "/dev/block/mmcblk0p1"}), False),
    "invalid-authorizes-true": (_variant(authorizes=True), False),
    "invalid-flashable": (_variant(flashable=True, status="FLASHABLE"), False),
    "invalid-hw-claimed": (_variant(hw_proven=1), False),
    "invalid-empty-design": (_variant(**{
        "dm_verity.enabled_design": False, "dm_verity.hash_algo": None,
        "dm_verity.data_block_size": None, "dm_verity.hash_block_size": None,
        "dm_verity.error_mode": None, "fs_verity.enabled_design": False,
        "fs_verity.hash_algo": None, "fs_verity.block_size": None}), False),
    "invalid-unknown-algo": (_variant(**{
        "dm_verity.hash_algo": "md5"}), False),
    "invalid-fs-block-size": (_variant(**{
        "fs_verity.block_size": 1024}), False),
    "invalid-fec-roots-missing": (_variant(**{
        "dm_verity.fec_enabled_design": True}), False),
    "invalid-extra-key": (dict(baseline(), vbmeta_path="/x"), False),
    "invalid-signature-invented": (_variant(**{
        "fs_verity.signature": "sig", "fs_verity.keyring": ".fs-verity"}),
        False),
}


def load_fixtures(fixtures_dir=None):
    """Le fixtures/*.json ao lado deste modulo (ou dir dado)."""
    d = Path(fixtures_dir) if fixtures_dir else Path(__file__).parent / "fixtures"
    out = {}
    for p in sorted(d.glob("*.json")):
        out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
    return out


def deepcopy_design(design):
    return copy.deepcopy(design)
