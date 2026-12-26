"""pstore/ramoops design-only model for rodin MT6899, kernel 7.3.

NAO-FLASHABLE, HW=0, authorizes=False.
Region is null (None): no reserved-memory address/size is claimed,
because no verified downstream ramoops carve-out is in scope here.
Nothing in this module writes anywhere: no persistent-store write,
no panic trigger, no sysfs entry, no device-tree instantiation.
"""
from dataclasses import dataclass

STATUS = "NAO-FLASHABLE"
HW = 0
AUTHORIZES = False

_ALLOWED_KEYS = frozenset({
    "status", "hw", "authorizes", "backend", "region",
    "region_base", "region_size", "record_size", "console_size",
    "ftrace_size", "pmsg_size", "ecc", "dt_node_status",
    "compatible_claim", "write_enabled", "panic_trigger",
    "sysfs_write", "reserved_memory_claim",
})
_SIZE_KEYS = ("record_size", "console_size", "ftrace_size", "pmsg_size")
_FALSE_KEYS = ("write_enabled", "panic_trigger", "sysfs_write",
               "reserved_memory_claim")


@dataclass(frozen=True)
class Pstore11Design:
    status: str = STATUS
    hw: int = HW
    authorizes: bool = AUTHORIZES
    backend: str = "ramoops-design-only"
    region: object = None
    region_base: object = None
    region_size: object = None
    record_size: object = None
    console_size: object = None
    ftrace_size: object = None
    pmsg_size: object = None
    ecc: object = None
    dt_node_status: str = "absent"
    compatible_claim: object = None
    write_enabled: bool = False
    panic_trigger: bool = False
    sysfs_write: bool = False
    reserved_memory_claim: bool = False


def canonical_design():
    """Return the only accepted design, as a plain dict."""
    d = Pstore11Design()
    return {k: getattr(d, k) for k in sorted(_ALLOWED_KEYS)}


def validate_design(design):
    """Fail closed: raise ValueError on any deviation. Return True if ok."""
    if not isinstance(design, dict):
        raise ValueError("design must be a dict")
    keys = set(design)
    if keys - _ALLOWED_KEYS:
        raise ValueError("unknown keys: %s" % sorted(keys - _ALLOWED_KEYS))
    if _ALLOWED_KEYS - keys:
        raise ValueError("missing keys: %s" % sorted(_ALLOWED_KEYS - keys))
    if design["status"] != STATUS:
        raise ValueError("status must be NAO-FLASHABLE")
    if design["hw"] is not HW or isinstance(design["hw"], bool):
        raise ValueError("hw must be exactly 0")
    if design["authorizes"] is not False:
        raise ValueError("authorizes must be False")
    if design["backend"] != "ramoops-design-only":
        raise ValueError("backend must stay design-only, never active")
    # Region null: no address, no size, no carve-out may be invented.
    for key in ("region", "region_base", "region_size"):
        if design[key] is not None:
            raise ValueError("%s must be None (region null)" % key)
    for key in _SIZE_KEYS:
        if design[key] is not None:
            raise ValueError("%s must be None until region is verified" % key)
    if design["ecc"] is not None:
        raise ValueError("ecc must be None until region is verified")
    if design["dt_node_status"] not in ("absent", "disabled"):
        raise ValueError("dt node must be absent or disabled")
    if design["compatible_claim"] is not None:
        raise ValueError("no compatible claim may be instantiated")
    for key in _FALSE_KEYS:
        if design[key] is not False:
            raise ValueError("%s must be False: never write" % key)
    return True
