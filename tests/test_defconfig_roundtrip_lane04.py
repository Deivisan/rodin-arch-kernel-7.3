"""Lane04 build/qemu: defconfig round-trip/fonte-unica/atuacao.

NAO-FLASHABLE, HW=0, LOCAL sem push. Rodar:
  python3 -m unittest tests.test_defconfig_roundtrip_lane04 -v
  (a partir do staging; base real via RODIN_ROOT ou caminho padrao)
"""
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve()
CHECKER = HERE.parents[1] / "scripts/check-rodin-defconfig-roundtrip.py"
BASE = pathlib.Path(os.environ.get(
    "RODIN_ROOT",
    HERE.parents[1]))

spec = importlib.util.spec_from_file_location("rt", CHECKER)
rt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rt)

CLEAN_DEFCONFIG = """# rodin NAO-FLASHABLE HW=0
CONFIG_LOCALVERSION="-rodin-7.3-nao-flashable"
CONFIG_ARCH_MEDIATEK=y
CONFIG_COMMON_CLK_MT6899=y
CONFIG_PINCTRL_MT6899=y
CONFIG_MODULE_SIG_FORCE=y
# CONFIG_DEVMEM is not set
# CONFIG_DEVKMEM is not set
# CONFIG_PROC_KCORE is not set
# CONFIG_MODULE_FORCE_LOAD is not set
# CONFIG_KGDB is not set
# CONFIG_KDB is not set
# CONFIG_PERF_EVENTS is not set
# CONFIG_UPROBES is not set
# CONFIG_FUNCTION_TRACER is not set
# CONFIG_GPIO_SYSFS is not set
# CONFIG_WWAN is not set
# CONFIG_PCI_ENDPOINT is not set
# CONFIG_DWMAC_MEDIATEK is not set
# CONFIG_USB_NET_DRIVERS is not set
# CONFIG_NET_MEDIATEK_STAR_EMAC is not set
# CONFIG_KUNIT is not set
# CONFIG_RMNET is not set
# CONFIG_USB_USBNET is not set
# CONFIG_UAPI_HEADER_TEST is not set
# CONFIG_NET_VENDOR_MEDIATEK is not set
CONFIG_PANIC_TIMEOUT=0
CONFIG_MODPROBE_PATH="/usr/bin/modprobe"
"""
CLEAN_FRAG = """# fragmento NAO-FLASHABLE HW=0
CONFIG_ARCH_MEDIATEK=y
# CONFIG_MTK_SCP_MT6899 is not set
"""


def make_root(tmp, defconfig=CLEAN_DEFCONFIG, frags=None):
    cfg = pathlib.Path(tmp) / "arch/arm64/configs"
    cfg.mkdir(parents=True)
    (cfg / "rodin_defconfig").write_text(defconfig)
    for name, text in (frags or
                       {"rodin-73-x.config": CLEAN_FRAG}).items():
        (cfg / name).write_text(text)
    return pathlib.Path(tmp)


def resolved_for(defconfig=CLEAN_DEFCONFIG, extra=""):
    lines = [l for l in defconfig.splitlines()
             if l.startswith(("CONFIG_", "# CONFIG_"))]
    return "\n".join(lines) + "\nCONFIG_TTY=y\n" + extra


class TestClean(unittest.TestCase):
    def test_strict_pass_com_resolvido(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp)
            res = root / ".config"
            res.write_text(resolved_for())
            findings, stats = rt.audit(root, str(res))
            self.assertEqual(findings, set())
            self.assertEqual(stats["resolved_y"], 5)

    def test_sem_resolvido_e_finding(self):
        with tempfile.TemporaryDirectory() as tmp:
            findings, _ = rt.audit(make_root(tmp), None)
            self.assertEqual(findings, {"RESOLVED-MISSING@defconfig"})


class TestNegativos(unittest.TestCase):
    def audit_mut(self, defconfig=None, frags=None, resolved=None):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = make_root(tmp, defconfig or CLEAN_DEFCONFIG, frags)
        res = None
        if resolved is not None:
            res = str(root / ".config")
            pathlib.Path(res).write_text(resolved)
        return rt.audit(root, res)[0]

    def test_parse(self):
        for mut, code in [
                ("CONFIG_ARCH_MEDIATEK=y\n", "DUPLICATE"),
                ("CONFIG_X=n\n", "LITERAL-N"),
                ("CONFIG_X=false\n", "BAD-VALUE"),
                ("CONFIG_X=yes\n", "BAD-VALUE"),
                ("CONFIG_X=\n", "BAD-VALUE"),
                ("CONFIG_X=rodin\n", "BAD-VALUE"),
                ("CONFIG_X =y\n", "MALFORMED"),
                ("CONFIG_COMMON_CLK_MEDIATEK=y\n", "PROMPTLESS-DIRECT"),
                ("CONFIG_MTK_SCP_MT6899=m\n", "LOCAL-IN-DEFCONFIG"),
                ("CONFIG_KEXEC=y\n", "REBOOT-ACT"),
                ("CONFIG_MAGIC_SYSRQ=y\n", "REBOOT-ACT"),
                ("CONFIG_INPUT_UINPUT=y\n", "RAW-HW"),
                ("CONFIG_SCSI_UFS_BSG=y\n", "RAW-HW"),
                ("CONFIG_DEBUG_FS=y\n", "DEBUG-ACT"),
                ("CONFIG_KPROBES=y\n", "DEBUG-ACT"),
                ("CONFIG_SND_SOC_MT8195=m\n", "FOREIGN-DRIVER"),
                ("CONFIG_SCSI_HISI_SAS=y\n", "FOREIGN-DRIVER"),
                ("CONFIG_KUNIT=m\n", "TEST-IN-PROD"),
                ("CONFIG_PCI_ENDPOINT_TEST=m\n", "TEST-IN-PROD"),
                ("CONFIG_SCSI_UFS_MEDIATEK=y\n", "STORAGE-BUILTIN"),
                ("CONFIG_PANIC_TIMEOUT=-1\n", "PANIC-REBOOT"),
                ("CONFIG_BPF_UNPRIV_DEFAULT_OFF=n\n", "LITERAL-N"),
                ("# CONFIG_BPF_UNPRIV_DEFAULT_OFF is not set\n",
                 "BPF-UNPRIV-ON"),
                ('CONFIG_MODPROBE_PATH="/system/bin/modprobe"\n',
                 "MODPROBE-PATH"),
                ('CONFIG_CMDLINE="console=ttynull"\n', "CMDLINE"),
                ("CONFIG_THERMAL_EMERGENCY_POWEROFF_DELAY_MS=100\n",
                 "THERMAL-POWEROFF-DELAY"),
        ]:
            # PANIC/MODPROBE duplicam simbolo limpo: troca, nao anexa.
            base = CLEAN_DEFCONFIG
            for sym in ("PANIC_TIMEOUT", "MODPROBE_PATH"):
                if f"CONFIG_{sym}=" in mut:
                    base = "\n".join(
                        l for l in base.splitlines()
                        if not l.startswith(f"CONFIG_{sym}=")) + "\n"
            findings = self.audit_mut(base + mut)
            self.assertTrue(any(f.startswith(code) for f in findings),
                            (mut, code, findings))

    def test_ausencia_nao_e_off(self):
        # Lote0418: DEVMEM (default y) sem pin off = desconhecido.
        mut = CLEAN_DEFCONFIG.replace("# CONFIG_DEVMEM is not set\n", "")
        self.assertIn("ABSENT-UNKNOWN:DEVMEM@rodin_defconfig",
                      self.audit_mut(mut))
        mut = CLEAN_DEFCONFIG.replace("# CONFIG_KGDB is not set\n", "")
        self.assertIn("ABSENT-UNKNOWN:KGDB@rodin_defconfig",
                      self.audit_mut(mut))
        mut = CLEAN_DEFCONFIG.replace("CONFIG_MODULE_SIG_FORCE=y\n", "")
        self.assertTrue(any(f.startswith("REQUIRED-ON-MISSING")
                            for f in self.audit_mut(mut)))

    def test_fonte_unica(self):
        div = {"rodin-73-x.config":
               "# NAO-FLASHABLE\nCONFIG_ARCH_MEDIATEK=m\n"}
        self.assertTrue(any(f.startswith("DIVERGE:ARCH_MEDIATEK")
                            for f in self.audit_mut(frags=div)))
        conf = {"rodin-73-a.config": "# NAO-FLASHABLE\nCONFIG_X=y\n",
                "rodin-73-b.config": "# NAO-FLASHABLE\nCONFIG_X=m\n"}
        self.assertTrue(any(f.startswith("FRAG-CONFLICT:X")
                            for f in self.audit_mut(frags=conf)))
        unc = {"rodin-73-x.config":
               "# NAO-FLASHABLE\nCONFIG_SIMBOLO_NOVO=y\n"}
        self.assertTrue(any(
            f.startswith("FRAG-ONLY-UNCLASSIFIED:SIMBOLO_NOVO")
            for f in self.audit_mut(frags=unc)))
        empty = {"rodin-73-x.config": "# so comentario\n"}
        got = self.audit_mut(frags=empty)
        self.assertIn("EMPTY-FRAGMENT@rodin-73-x.config", got)
        self.assertIn("NO-NAO-FLASHABLE@rodin-73-x.config", got)

    def test_header_contraditorio(self):
        mut = ("# savedefconfig canonico, 999 linhas\n"
               "# NAO e savedefconfig canonico: e seed\n"
               + CLEAN_DEFCONFIG)
        got = self.audit_mut(mut)
        self.assertIn("HEADER-CONTRADICTION@rodin_defconfig", got)
        self.assertTrue(any(f.startswith("HEADER-LINECOUNT")
                            for f in got))
        # Claim =y/=m mentiroso: antes passava (so linhas conferidas).
        mut = "# contagem atual: (999 =y, 87 =m)\n" + CLEAN_DEFCONFIG
        got = self.audit_mut(mut)
        self.assertTrue(any(f.startswith("HEADER-YM:claim=999y/87m")
                            for f in got), got)
        # So o "NAO e ... canonico" nao e contradicao (substring).
        mut = "# NAO e savedefconfig canonico: e seed\n" + CLEAN_DEFCONFIG
        self.assertNotIn("HEADER-CONTRADICTION@rodin_defconfig",
                         self.audit_mut(mut))

    def test_resolvido_drop_e_default_perigoso(self):
        # Seed pede ARCH_MEDIATEK=y, resolvido descartou: FAIL.
        res = resolved_for().replace("CONFIG_ARCH_MEDIATEK=y\n", "")
        got = self.audit_mut(resolved=res)
        self.assertTrue(any(f.startswith("ROUNDTRIP-DROP:ARCH")
                            for f in got))
        # Default perigoso invisivel no seed aparece no resolvido.
        res = resolved_for(extra="CONFIG_KEXEC=y\n"
                                 "CONFIG_DEVKMEM=y\n")
        got = self.audit_mut(resolved=res)
        self.assertIn("REBOOT-ACT:KEXEC=y@resolved", got)
        self.assertIn("RESOLVED-REQUIRED-OFF-ON:DEVKMEM=y", got)


class TestBaseReal(unittest.TestCase):
    def test_findings_iguais_a_divida(self):
        if not BASE.is_dir():
            self.skipTest(f"base ausente: {BASE}")
        findings, stats = rt.audit(BASE, None)
        self.assertEqual(findings, set(rt.DEBT))
        self.assertEqual((stats["lines"], stats["symbols"],
                          stats["y"], stats["m"], stats["n"]),
                         (2302, 2080, 516, 87, 1461))  # +2 pins off ff917a2 (RODIN_GNSS/CONNSYS_WIFI_BT)

    def _copy_base_configs(self, tmp):
        dst = pathlib.Path(tmp) / "arch/arm64/configs"
        dst.mkdir(parents=True)
        for f in (BASE / "arch/arm64/configs").iterdir():
            shutil.copy(f, dst / f.name)
        return pathlib.Path(tmp)

    def test_divida_nova_e_quitada_quebram(self):
        if not BASE.is_dir():
            self.skipTest(f"base ausente: {BASE}")
        with tempfile.TemporaryDirectory() as tmp:
            root = self._copy_base_configs(tmp)
            p = root / "arch/arm64/configs/rodin_defconfig"
            p.write_text(p.read_text() + "CONFIG_UIO=y\n")
            findings, _ = rt.audit(root, None)
            self.assertIn("RAW-HW:UIO=y@rodin_defconfig",
                          findings - set(rt.DEBT))
        with tempfile.TemporaryDirectory() as tmp:
            root = self._copy_base_configs(tmp)
            p = root / "arch/arm64/configs/rodin_defconfig"
            # caca-1050 lane05 quitou ABSENT-UNKNOWN:DEVKMEM (pin off
            # explicito); mutante de divida quitada usa RAW-HW UINPUT.
            p.write_text(p.read_text().replace(
                "CONFIG_INPUT_UINPUT=y\n",
                "# CONFIG_INPUT_UINPUT is not set\n", 1))
            findings, _ = rt.audit(root, None)
            self.assertIn("RAW-HW:INPUT_UINPUT=y@rodin_defconfig",
                          set(rt.DEBT) - findings)

    def test_cli_rc(self):
        def run(*args):
            return subprocess.run(
                [sys.executable, str(CHECKER), *args],
                capture_output=True, text=True).returncode
        self.assertEqual(run("--root", "/nonexistent-rodin"), 2)
        if BASE.is_dir():
            self.assertEqual(run("--root", str(BASE)), 0)
            self.assertEqual(run("--root", str(BASE), "--strict"), 1)
            self.assertEqual(run("--root", str(BASE), "--resolved",
                                 "/nonexistent/.config"), 2)


if __name__ == "__main__":
    unittest.main()
