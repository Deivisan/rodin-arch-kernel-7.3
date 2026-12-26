"""CLI fail-closed: quota17_check.py <fixture.json> [...] -> PASS/FAIL.

Exit 0 somente se todas passarem; 1 se alguma falhar; 2 uso/IO.
Nao executa hardware, nao autoriza nada.
"""
import sys

sys.dont_write_bytecode = True

from quota17_model import validate_text  # noqa: E402


def main(argv):
    if len(argv) < 2:
        print("usage: quota17_check.py <fixture.json> [...]")
        return 2
    rc = 0
    for path in argv[1:]:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                text = fh.read()
        except OSError as exc:
            print("FAIL %s io:%s" % (path, exc))
            rc = 2
            continue
        errs = validate_text(text)
        if errs:
            print("FAIL %s %s" % (path, ",".join(errs)))
            if rc == 0:
                rc = 1
        else:
            print("PASS %s" % path)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
