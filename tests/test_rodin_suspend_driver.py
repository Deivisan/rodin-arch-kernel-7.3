#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutant tests for scripts/check-rodin-suspend-driver.py.

Builds a synthetic minimal tree (skeleton copied from this repo,
synthetic defconfig/fragment/DTSI pins), proves the checker passes
on it, then proves each mutant is rejected: CONFIG_SUSPEND=y,
s2idle status okay, probe refusal removed, suspend_set_ops added,
Kconfig default y, and the suspend/cpuidle-adjacent pins
(HIBERNATION/PM_USERSPACE_AUTOSLEEP/CPU_IDLE_GOV_MENU/IDLE_INJECT
enabled, MTK_MT6899_SUSPEND_RODIN pin dropped, .valid accepting,
mediatek,mt6899-suspend DTS node flipped okay or dropped,
binding status const relaxed, mini-build OBJECTS entry
dropped, and comment/indent decoys: not-set pin quoted in
another comment or indented, duplicate CONFIG_SUSPEND=n
assignment, suspend node or s2idle status inside a DTS
comment, binding const disabled inside a YAML comment).
No hardware, no build: NAO-FLASHABLE, HW=0.
Run: python3 tests/test_rodin_suspend_driver.py
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-suspend-driver.py"
SKELETON = [
    "drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c",
    "drivers/misc/mediatek/suspend/mt6899-suspend-gate.h",
    "drivers/misc/mediatek/suspend/Kconfig.mt6899-suspend",
    "drivers/misc/mediatek/suspend/Makefile.mt6899-suspend",
]
CONFIG_OFF = "".join(
    f"# CONFIG_{s} is not set\n"
    for s in ["SUSPEND", "PM_SLEEP", "CPU_IDLE", "ARM_PSCI_CPUIDLE",
              "MTK_MT6899_SUSPEND_RODIN", "HIBERNATION",
              "PM_USERSPACE_AUTOSLEEP", "PM_WAKELOCKS",
              "CPU_IDLE_GOV_MENU", "CPU_IDLE_GOV_TEO",
              "CPU_IDLE_THERMAL", "IDLE_INJECT"])
PARAMS = [("cpuoff_l", "cpuoff-l", "0x00010000"),
          ("cpuoff_m", "cpuoff-m", "0x00010000"),
          ("cpuoff_b", "cpuoff-b", "0x00010000"),
          ("clusteroff_l", "clusteroff-l", "0x01010001"),
          ("clusteroff_m", "clusteroff-m", "0x01010001"),
          ("clusteroff_b", "clusteroff-b", "0x01010001"),
          ("mcusysoff_l", "mcusysoff-l", "0x02010007"),
          ("mcusysoff_m", "mcusysoff-m", "0x02010007"),
          ("mcusysoff_b", "mcusysoff-b", "0x02010007"),
          ("system_vcore", "system-vcore", "0x020100ff"),
          ("s2idle", "s2idle", "0x020180ff")]


def make_tree(base: Path) -> Path:
    for rel in SKELETON:
        dst = base / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dst)
    for rel in ["arch/arm64/configs/rodin_defconfig",
                "arch/arm64/configs/rodin-73-power-failclosed.config"]:
        dst = base / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(CONFIG_OFF)
    states = "".join(
        f'\t\t\t{label}: {name} {{\n\t\t\t\tstatus = "disabled";\n'
        f"\t\t\t\tarm,psci-suspend-param = <{val}>;\n\t\t\t}};\n"
        for label, name, val in PARAMS)
    dtsi = base / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
    dtsi.parent.mkdir(parents=True, exist_ok=True)
    node = ('\tsuspend {\n\t\tcompatible = "'
            'mediatek,mt6899-suspend";\n'
            '\t\tstatus = "disabled";\n\t};\n')
    dtsi.write_text(node + "\t\tidle-states {\n" + states
                    + "\t\t};\n")
    wiring = {
        "Documentation/devicetree/bindings/power/"
        "mediatek,mt6899-suspend.yaml":
            "const: mediatek,mt6899-suspend\nconst: disabled\n"
            "required:\n  - compatible\n  - status\n"
            "unevaluatedProperties: false\n",
        "scripts/ci/dt-binding-expected.txt":
            "power/mediatek,mt6899-suspend.yaml\n",
        "scripts/ci/mini-build.sh":
            'check-rodin-suspend-driver.py" --root "$ROOT"\n'
            "drivers/misc/mediatek/suspend/"
            "mt6899-suspend-rodin.c\n"
            "drivers/misc/mediatek/suspend/"
            "mt6899-suspend-gate.h\n"
            "\tdrivers/misc/mediatek/suspend/"
            "mt6899-suspend-rodin.o\n"
            "mt6899_suspend_probe$\nmt6899-suspend-rodin.ko\n"
            "# CONFIG_MTK_MT6899_SUSPEND_RODIN is not set\n",
        "scripts/ci/inject_mt6899_overlay.py":
            "Kconfig.mt6899-suspend\nMTK_MT6899_SUSPEND_RODIN\n"
            '"obj-y += suspend/" not in\n',
        "scripts/ci/run-lane-tests.sh":
            "tests/test_rodin_suspend_driver.py tests/test_rodin_termica_doc_cells.py tests/test_rodin_charger_doc_cells.py\n",
        ".github/workflows/ci-guardas.yml":
            "python3 scripts/check-rodin-suspend-resume-policy.py\n"
            "python3 tests/test_73_real_suspend_resume_policy.py\n",
    }
    for rel, text in wiring.items():
        dst = base / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(text)
    return base


def run_checker(root: Path) -> int:
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True).returncode


def mutate(root: Path, rel: str, old: str, new: str):
    p = root / rel
    text = p.read_text()
    assert old in text, f"mutant anchor missing in {rel}: {old!r}"
    p.write_text(text.replace(old, new, 1))


def main() -> int:
    failures = []
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        clean = make_tree(base / "clean")
        if run_checker(clean) != 0:
            failures.append("clean tree must pass (exit 0)")

        mutants = [
            ("suspend-y", "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_SUSPEND is not set", "CONFIG_SUSPEND=y"),
            ("cpuidle-y", "arch/arm64/configs/rodin-73-power-failclosed.config",
             "# CONFIG_ARM_PSCI_CPUIDLE is not set",
             "CONFIG_ARM_PSCI_CPUIDLE=y"),
            ("skeleton-y", "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_CPU_IDLE is not set",
             "# CONFIG_CPU_IDLE is not set\nCONFIG_MTK_MT6899_SUSPEND_RODIN=y"),
            ("skeleton-pin-dropped", "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_MTK_MT6899_SUSPEND_RODIN is not set\n", ""),
            ("hibernation-y", "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_HIBERNATION is not set", "CONFIG_HIBERNATION=y"),
            ("autosleep-y",
             "arch/arm64/configs/rodin-73-power-failclosed.config",
             "# CONFIG_PM_USERSPACE_AUTOSLEEP is not set",
             "CONFIG_PM_USERSPACE_AUTOSLEEP=y"),
            ("gov-menu-y", "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_CPU_IDLE_GOV_MENU is not set",
             "CONFIG_CPU_IDLE_GOV_MENU=y"),
            ("idle-inject-y",
             "arch/arm64/configs/rodin-73-power-failclosed.config",
             "# CONFIG_IDLE_INJECT is not set", "CONFIG_IDLE_INJECT=y"),
            ("s2idle-okay", "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
             's2idle: s2idle {\n\t\t\t\tstatus = "disabled";',
             's2idle: s2idle {\n\t\t\t\tstatus = "okay";'),
            ("dts-node-okay", "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
             "\t\tidle-states {\n",
             '\t\tsuspend-rodin {\n'
             '\t\t\tcompatible = "mediatek,mt6899-suspend";\n'
             '\t\t\tstatus = "okay";\n\t\t};\n\t\tidle-states {\n'),
            ("probe-binds", SKELETON[0],
             "return mt6899_suspend_gate_probe(shape);\n}\n\n"
             "static const struct of_device_id",
             "return 0;\n}\n\nstatic const struct of_device_id"),
            ("valid-accepts", SKELETON[1],
             "\t(void)state;\n\treturn 0;",
             "\t(void)state;\n\treturn 1;"),
            ("gate-lock-flip", SKELETON[1],
             "#define MT6899_SUSPEND_ENABLED 0",
             "#define MT6899_SUSPEND_ENABLED 1"),
            ("ops-registered", SKELETON[0],
             "module_platform_driver(mt6899_suspend_driver);",
             "suspend_set_ops(&mt6899_suspend_ops);\n"
             "module_platform_driver(mt6899_suspend_driver);"),
            ("kconfig-default-y",
             "drivers/misc/mediatek/suspend/Kconfig.mt6899-suspend",
             '\ttristate "MediaTek MT6899 rodin suspend skeleton (fail-closed)"',
             '\ttristate "MediaTek MT6899 rodin suspend skeleton (fail-closed)"\n'
             "\tdefault y"),
            ("node-dropped", "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
             'compatible = "mediatek,mt6899-suspend";',
             'compatible = "mediatek,mt6899-suspend-x";'),
            ("binding-relaxed",
             "Documentation/devicetree/bindings/power/"
             "mediatek,mt6899-suspend.yaml",
             "const: disabled", "enum: [disabled, okay]"),
            ("binding-required-dropped",
             "Documentation/devicetree/bindings/power/"
             "mediatek,mt6899-suspend.yaml",
             "required:\n  - compatible\n  - status\n",
             "required:\n  - compatible\n"),
            ("objects-dropped", "scripts/ci/mini-build.sh",
             "drivers/misc/mediatek/suspend/"
             "mt6899-suspend-rodin.o\n", ""),
            ("param-drift", "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
             "arm,psci-suspend-param = <0x020180ff>;",
             "arm,psci-suspend-param = <0x02018000>;"),
            ("config-pin-comment-decoy",
             "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_SUSPEND is not set",
             "# nota: # CONFIG_SUSPEND is not set (decoy)"),
            ("config-pin-indent-decoy",
             "arch/arm64/configs/rodin-73-power-failclosed.config",
             "# CONFIG_SUSPEND is not set",
             " # CONFIG_SUSPEND is not set"),
            ("config-duplicate-assign",
             "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_SUSPEND is not set",
             "# CONFIG_SUSPEND is not set\nCONFIG_SUSPEND=n"),
            ("dts-node-commented",
             "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
             '\tsuspend {\n\t\tcompatible = '
             '"mediatek,mt6899-suspend";\n'
             '\t\tstatus = "disabled";\n\t};\n',
             '\t/* suspend {\n\t\tcompatible = '
             '"mediatek,mt6899-suspend";\n'
             '\t\tstatus = "disabled";\n\t}; */\n'),
            ("idle-status-commented",
             "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
             's2idle: s2idle {\n\t\t\t\tstatus = "disabled";',
             's2idle: s2idle {\n\t\t\t\t'
             '/* status = "disabled"; */'),
            ("binding-const-comment-decoy",
             "Documentation/devicetree/bindings/power/"
             "mediatek,mt6899-suspend.yaml",
             "const: disabled\n",
             "# const: disabled\nconst: okay\n"),
        ]
        for name, rel, old, new in mutants:
            tree = make_tree(base / name)
            mutate(tree, rel, old, new)
            rc = run_checker(tree)
            print(f"mutant {name}: checker exit={rc} (want !=0)")
            if rc == 0:
                failures.append(f"mutant {name} not rejected")

    if failures:
        for f in failures:
            print(f"FAIL: {f}")
        return 1
    print("PASS: clean tree accepted, all mutants rejected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
