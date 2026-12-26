#!/usr/bin/env python3
"""CLI fail-closed mailbox7. Uso: mailbox7_check.py <fixture.json> [...] rc 0/1/2."""
import json,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).parent))
from mailbox7_fsm import validate
def main(argv):
    if not argv: print("uso: mailbox7_check.py <json> [...]"); return 2
    rc=0
    for a in argv:
        try: doc=json.loads(pathlib.Path(a).read_text())
        except Exception as ex: print(f"FAIL {a}: leitura {ex}"); rc=1; continue
        errs=validate(doc)
        if errs: rc=1; print(f"FAIL {a}: "+"; ".join(errs))
        else: print(f"PASS {a}")
    return rc
if __name__=="__main__": raise SystemExit(main(sys.argv[1:]))
