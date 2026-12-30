#!/usr/bin/env python3
"""Teste executavel lane25: normal PASS, mutantes FAIL (stdin).
(a) power_on return 0 (sucesso fake); (b) writel tuning sem
fonte; (c) ret=0 antes do return ret (allowlist furava);
(d) writel escondido entre "/*" e "*/" em strings (strip por
regex); (e) writeq; (f) token-paste CAT(write,l); (g)
line-splice write\\<newline>l; (h) iowrite32 -- (d)-(h) lane
0134, todos passavam antes da correcao.
Exit 0 se normal=0 e mutantes=1; senao 1. Imprime exit codes.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECK = ROOT / "scripts/check-rodin-usb-phy.py"
SRC = ROOT / "drivers/phy/mediatek/phy-mtk-xsphy-mt6899.c"


def run(text=None):
    cmd = [sys.executable, str(CHECK), "--root", str(ROOT)]
    if text is not None:
        cmd.append("--stdin")
    r = subprocess.run(cmd, input=text, capture_output=True, text=True)
    print((r.stdout or r.stderr).strip())
    return r.returncode


def main():
    normal = run()
    print(f"normal exit={normal}")
    text = SRC.read_text()
    muts = {
        "a-power_on-return0": text.replace(
            "static int mt6899_xsphy_power_on(struct phy *phy)\n{\n\t(void)phy;\n\treturn -ENODEV;",
            "static int mt6899_xsphy_power_on(struct phy *phy)\n{\n\t(void)phy;\n\treturn 0;"),
        "c-ret-zero": text.replace(
            "\treturn ret;\n}",
            "\tret = 0;\n\treturn ret;\n}"),
        "b-writel-tuning": text.replace(
            "\t(void)phy;\n\treturn -ENODEV;\n}\n\nstatic int mt6899_xsphy_power_off",
            "\t(void)phy;\n\twritel(0xdead, NULL);\n\treturn -ENODEV;\n}\n\nstatic int mt6899_xsphy_power_off"),
        "d-string-comment-writel": text.replace(
            "\t(void)phy;\n\treturn -ENODEV;\n}\n\nstatic int mt6899_xsphy_power_off",
            '\t(void)phy;\n\t(void)"/*"; writel(0xdead, NULL); (void)"*/";\n\treturn -ENODEV;\n}\n\nstatic int mt6899_xsphy_power_off'),
        "e-writeq": text.replace(
            "\t(void)phy;\n\treturn -ENODEV;\n}\n\nstatic int mt6899_xsphy_power_off",
            "\t(void)phy;\n\twriteq(0xdead, NULL);\n\treturn -ENODEV;\n}\n\nstatic int mt6899_xsphy_power_off"),
        "f-token-paste": text.replace(
            "\t(void)phy;\n\treturn -ENODEV;\n}\n\nstatic int mt6899_xsphy_power_off",
            "\t(void)phy;\n#define CAT(a,b) a##b\n\tCAT(write,l)(0xdead, NULL);\n\treturn -ENODEV;\n}\n\nstatic int mt6899_xsphy_power_off"),
        "g-line-splice": text.replace(
            "\t(void)phy;\n\treturn -ENODEV;\n}\n\nstatic int mt6899_xsphy_power_off",
            "\t(void)phy;\n\twrite\\\nl(0xdead, NULL);\n\treturn -ENODEV;\n}\n\nstatic int mt6899_xsphy_power_off"),
        "h-iowrite32": text.replace(
            "\t(void)phy;\n\treturn -ENODEV;\n}\n\nstatic int mt6899_xsphy_power_off",
            "\t(void)phy;\n\tiowrite32(0xdead, NULL);\n\treturn -ENODEV;\n}\n\nstatic int mt6899_xsphy_power_off"),
    }
    codes = {}
    for name, mutated in muts.items():
        if mutated == text:
            print(f"FAIL mutante {name} nao aplicou")
            return 1
        codes[name] = run(mutated)
        print(f"mutante {name} exit={codes[name]}")
    ok = normal == 0 and all(c == 1 for c in codes.values())
    print("PASS teste lane25" if ok else "FAIL teste lane25")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
