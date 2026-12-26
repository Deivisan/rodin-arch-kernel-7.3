"""Future layout sketch (arithmetic only, no region, no writes).

If a verified reserved-memory region ever appears upstream/downstream
with explicit owner approval, ramoops sub-areas (record/console/
ftrace/pmsg) must sum to at most the region size, each power-of-two
aligned. Until then every size stays None and this helper only
checks hypothetical numbers supplied by the caller; it assigns
nothing and authorizes nothing. NAO-FLASHABLE, HW=0.
"""

_ALIGN = 4096


def check_hypothetical_layout(region_size, parts):
    """Fail closed on bad hypothetical arithmetic. Returns True if sane.

    This never creates a region: region_size is a caller-supplied
    hypothetical, not a claim about rodin memory.
    """
    if isinstance(region_size, bool) or not isinstance(region_size, int):
        raise ValueError("region_size must be int")
    if region_size <= 0 or region_size % _ALIGN:
        raise ValueError("region_size must be positive and 4K aligned")
    if not isinstance(parts, dict) or not parts:
        raise ValueError("parts must be a non-empty dict")
    allowed = {"record", "console", "ftrace", "pmsg"}
    if set(parts) - allowed:
        raise ValueError("unknown part: %s" % sorted(set(parts) - allowed))
    total = 0
    for name, size in parts.items():
        if isinstance(size, bool) or not isinstance(size, int):
            raise ValueError("%s size must be int" % name)
        if size <= 0 or size % _ALIGN:
            raise ValueError("%s size must be positive and 4K aligned" % name)
        total += size
    if total > region_size:
        raise ValueError("parts exceed hypothetical region")
    return True
