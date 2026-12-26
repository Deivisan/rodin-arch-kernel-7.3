"""Write guard: every write path is refused, unconditionally.

NAO-FLASHABLE, HW=0, authorizes=False. Region null, never write.
"""
from pstore11_design import validate_design, canonical_design


def attempt_write(*args, **kwargs):
    raise PermissionError("pstore11: writes are never authorized")


def attempt_panic_trigger(*args, **kwargs):
    raise PermissionError("pstore11: panic trigger is never authorized")


def attempt_region_assign(base=None, size=None, **kwargs):
    raise PermissionError("pstore11: region stays null, assignment refused")


def assert_design_only(design=None):
    """Validate the canonical (or supplied) design; fail closed."""
    return validate_design(canonical_design() if design is None else design)
