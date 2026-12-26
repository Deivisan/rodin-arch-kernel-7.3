#!/usr/bin/env python3
# Lane1921: cpu-idle estrangeiro residual, NAO-FLASHABLE, HW=0.
# Contexto lane1793 sem flip: GOV_MENU/TEO + ARM_PSCI_CPUIDLE
# seguem canon ON; OFF exato CPU_IDLE_THERMAL + IDLE_INJECT.
# Furo provado na base 7f75f7fa: pin estrangeiro =n consistente
# nos 3 arquivos (CPU_IDLE/GOV_LADDER/MULTIPLE_DRIVERS/HALTPOLL/
# PSCI_DOMAIN/DT_IDLE_*) e apagar os pins off so do fragmento
# failclosed passavam nos 3 espelhos; estrangeiro =y e apagar
# GOV/PSCI passavam em defconfig-power (orfa) e watchdog-rtc;
# apagar pins off passava em watchdog-rtc. Nome test_73_real_*
# entra no glob do CI mini-build; sem skip: ausente e FAIL.
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TARGETS = ("rodin_defconfig", "rodin-73-power-failclosed.config",
           "seed-off.config")
FAILCLOSED = "rodin-73-power-failclosed.config"
ON = ()  # canon l1933: cpuidle OFF fail-closed (integracao 122)
OFF = ("CPU_IDLE", "CPU_IDLE_GOV_MENU", "CPU_IDLE_GOV_TEO", "ARM_PSCI_CPUIDLE", "CPU_IDLE_THERMAL", "IDLE_INJECT")
EXT = ("CPU_IDLE_GOV_LADDER",
       "CPU_IDLE_MULTIPLE_DRIVERS", "CPU_IDLE_GOV_HALTPOLL",
       "ARM_PSCI_CPUIDLE_DOMAIN", "DT_IDLE_STATES", "DT_IDLE_GENPD",
       "HALTPOLL_CPUIDLE")


def build(tmp):
    root = pathlib.Path(tmp) / "root"
    (root / "arch/arm64/configs").mkdir(parents=True)
    (root / "arch/arm64/boot/dts/mediatek").mkdir(parents=True)
    for p in (ROOT / "arch/arm64/configs").iterdir():
        if p.is_file():
            shutil.copy(p, root / "arch/arm64/configs" / p.name)
    for rel in ("arch/arm64/boot/dts/mediatek/mt6899.dtsi",
                "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"):
        shutil.copy(ROOT / rel, root / rel)
    return root


def drop(text, syms):
    return "\n".join(
        ln for ln in text.splitlines()
        if not any(f"CONFIG_{s}=" in ln or f"CONFIG_{s} " in ln
                   for s in syms)) + "\n"


def mutate(root, case):
    cfg = root / "arch/arm64/configs"
    if case == "sem-pin-fragmento":
        p = cfg / FAILCLOSED
        p.write_text(drop(p.read_text(), OFF))
        return
    names = TARGETS
    if case == "sem-pin-on":
        names = ("rodin_defconfig", "seed-off.config")
    for name in names:
        p = cfg / name
        text = p.read_text()
        if case == "estrangeiro-y":
            text += "".join(f"CONFIG_{s}=y\n" for s in EXT[1:])
        elif case == "pin-sem-espelho-n":
            text += "".join(f"# CONFIG_{s} is not set\n"
                            for s in EXT)
        elif case == "sem-pin-on":
            text = drop(text, OFF)  # canon OFF l1933
        elif case == "sem-pin-off":
            text = drop(text, OFF)
        p.write_text(text)


def run_all(root):
    cfg = root / "arch/arm64/configs"
    cmds = {
        "defconfig-power": [
            sys.executable, "-B",
            str(ROOT / "scripts/check-rodin-defconfig-power.py"),
            str(cfg / "rodin_defconfig")],
        "defconfig-frag": [
            sys.executable, "-B",
            str(ROOT / "scripts/check-rodin-defconfig-power.py"),
            str(cfg / "rodin_defconfig"), "--fragments", str(cfg)],
        "watchdog-rtc": [
            sys.executable, "-B",
            str(ROOT / "scripts/check-rodin-watchdog-rtc-suspend.py"),
            "--root", str(root)],
        "fonte-unica": [
            sys.executable, "-B",
            str(ROOT / "scripts/check-rodin-power-fonte-unica.py"),
            "--configs", str(cfg), "--effective"],
    }
    out = {}
    for name, cmd in cmds.items():
        r = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=60)
        out[name] = (r.returncode, r.stdout + r.stderr)
    return out


def cpuidle_fails(text):
    return [ln for ln in text.splitlines()
            if ("CPU_IDLE" in ln or "CPUIDLE" in ln or
                "IDLE_INJECT" in ln or "DT_IDLE" in ln) and
            ("FAIL" in ln or "cpuidle" in ln or
             "nao esta" in ln)]


class CpuidleExtL1921(unittest.TestCase):
    def test_ci_glob_cobre_este_teste(self):
        wf = ROOT / ".github/workflows/mini-build.yml"
        self.assertTrue(wf.is_file(), "mini-build.yml ausente")
        self.assertIn("tests/test_73_real_*.py", wf.read_text())

    def test_base_passa_nos_tres_espelhos(self):
        with tempfile.TemporaryDirectory() as td:
            res = run_all(build(td))
            for name in ("defconfig-power", "watchdog-rtc",
                         "fonte-unica"):
                self.assertEqual(res[name][0], 0,
                                 f"base {name}: {res[name][1]}")
            # --fragments tem FAIL pre-existente alheio a cpuidle
            # (checker orfao, outra lane); aqui zero linha cpuidle.
            self.assertEqual(cpuidle_fails(res["defconfig-frag"][1]),
                             [])

    def test_mutacoes_falham_nos_tres_espelhos(self):
        cases = ("estrangeiro-y", "pin-sem-espelho-n",
                 "sem-pin-fragmento", "sem-pin-on", "sem-pin-off")
        for case in cases:
            with self.subTest(case=case), \
                    tempfile.TemporaryDirectory() as td:
                root = build(td)
                mutate(root, case)
                res = run_all(root)
                for name in ("watchdog-rtc", "fonte-unica"):
                    self.assertEqual(
                        res[name][0], 1,
                        f"{case}: {name} rc={res[name][0]}")
                    self.assertTrue(
                        cpuidle_fails(res[name][1]),
                        f"{case}: {name} sem linha cpuidle")
                # defconfig-power sem --fragments nao le o
                # fragmento; nesse caso o espelho e o modo
                # --fragments, com linha cpuidle explicita.
                if case == "sem-pin-fragmento":
                    self.assertTrue(
                        cpuidle_fails(res["defconfig-frag"][1]),
                        "sem-pin-fragmento: defconfig-frag sem "
                        "linha cpuidle")
                else:
                    self.assertEqual(
                        res["defconfig-power"][0], 1,
                        f"{case}: defconfig-power "
                        f"rc={res['defconfig-power'][0]}")
                    self.assertTrue(
                        cpuidle_fails(res["defconfig-power"][1]))


if __name__ == "__main__":
    unittest.main()
