#!/usr/bin/env python3
# Fail-closed: KEYS explicito, trusted/encrypted/PF_KEY/xt_bpf off.
# NAO-FLASHABLE, HW=0. KEYS so entrava via select do FS_ENCRYPTION
# (invisivel, sem pin); TRUSTED_KEYS selaria com TPM/TEE que o rodin
# nao tem (estrangeiro); NET_KEY e PF_KEYv2 deprecated (XFRM_USER e o
# caminho mantido); NETFILTER_XT_MATCH_BPF e match cBPF legado.
# Arquivo ausente/vazio, pin duplicado/malformado ou fragmento
# religando = FAIL, nunca skip.
import argparse
import re
import sys
from pathlib import Path

ON = ("KEYS", "FS_ENCRYPTION", "XFRM_USER")
OFF = ("TRUSTED_KEYS", "ENCRYPTED_KEYS", "PERSISTENT_KEYRINGS",
       "BIG_KEYS", "KEY_DH_OPERATIONS", "NET_KEY", "NET_KEY_MIGRATE",
       "NETFILTER_XT_MATCH_BPF")
MIRRORS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/seed-off.config",
           "arch/arm64/configs/rodin-73-security-keys.config")
SYM = re.compile(r"^(?:# )?(CONFIG_[A-Z0-9_]+)(?:=.*| is not set)$")


def check_mirror(root, rel, errors):
    p = root / rel
    if not p.is_file() or not p.read_text(errors="strict").strip():
        errors.append(f"{rel}: ausente/vazio (fail-closed, sem skip)")
        return
    lines = p.read_text(errors="strict").splitlines()
    for sym in ON:
        want = f"CONFIG_{sym}=y"
        if lines.count(want) != 1:
            errors.append(f"{rel}: {want} x{lines.count(want)} (quer 1)")
    for sym in OFF:
        want = f"# CONFIG_{sym} is not set"
        if lines.count(want) != 1:
            errors.append(f"{rel}: {want} x{lines.count(want)} (quer 1)")
    for ln in lines:
        m = SYM.match(ln)
        if m and m.group(1)[7:] in ON + OFF:
            ok = ln in {f"CONFIG_{s}=y" for s in ON} | \
                 {f"# CONFIG_{s} is not set" for s in OFF}
            if not ok:
                errors.append(f"{rel}: linha conflitante/malformada: {ln}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    errors = []
    for rel in MIRRORS:
        check_mirror(root, rel, errors)
    frag_dir = root / "arch/arm64/configs"
    frags = sorted(frag_dir.glob("rodin-73-*.config")) \
        if frag_dir.is_dir() else []
    if not frags:
        errors.append("nenhum fragmento rodin-73-*.config (sem skip)")
    for frag in frags:
        if frag.name == "rodin-73-security-keys.config":
            continue
        for ln in frag.read_text(errors="strict").splitlines():
            # Qualquer atribuicao a simbolo pinado conta, nao so
            # =[ym] exato: CONFIG_KEYS=n derruba o ON e
            # CONFIG_TRUSTED_KEYS=y<espaco> religa o OFF (fail-open).
            m = re.match(r"^CONFIG_([A-Za-z0-9_]+)=(.*)$", ln)
            if m:
                sym, val = m.group(1), m.group(2).strip()
                if sym in ON and val != "y":
                    errors.append(f"{frag.name}: derruba pin ON {ln}")
                if (sym in OFF or sym.startswith(
                        ("TRUSTED_KEYS_", "ENCRYPTED_KEYS_"))) \
                        and val != "n":
                    errors.append(f"{frag.name}: religa {ln}")
            m = re.match(r"^# CONFIG_([A-Za-z0-9_]+) is not set$", ln)
            if m and m.group(1) in ON:
                errors.append(f"{frag.name}: derruba pin ON {ln}")
    if errors:
        print("FAIL security-keys:", *errors, sep="\n  ", file=sys.stderr)
        return 1
    print(f"security-keys OK: {len(ON)} ON + {len(OFF)} OFF x "
          f"{len(MIRRORS)} espelhos, {len(frags)} fragmentos limpos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
