#!/usr/bin/env python3
# Lane1908: BT estrangeiro/residual fail-closed (NAO-FLASHABLE, HW=0).
# Anti-Skipped: arquivo ausente = FAIL, nunca skip.
import importlib.util
import pathlib
import shutil
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-bt-ext-disabled.py"
MINI = ROOT / "scripts/ci/mini-build.sh"


def load_checker():
    assert CHECKER.is_file(), f"checker ausente: {CHECKER}"
    spec = importlib.util.spec_from_file_location("bt_ext", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def real_texts(mod):
    texts = {}
    cfg_dir = ROOT / mod.CONFIGS_DIR
    assert cfg_dir.is_dir(), f"configs ausente: {cfg_dir}"
    for cfg in sorted(cfg_dir.rglob("*")):
        if cfg.is_file():
            rel = cfg.relative_to(cfg_dir).as_posix()
            texts[f"{mod.CONFIGS_DIR}/{rel}"] = cfg.read_text()
    for rel in mod.MIRRORS:
        assert rel in texts, f"espelho ausente: {rel}"
    return texts


class BtExtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_checker()
        cls.texts = real_texts(cls.mod)

    def mutated(self, rel, fn):
        texts = dict(self.texts)
        texts[rel] = fn(texts[rel])
        return self.mod.check_texts(texts)

    def test_estado_real_pass(self):
        self.assertEqual(self.mod.check_texts(self.texts), [])
        self.assertEqual(len(self.mod.PINNED_OFF), 61)

    def test_wiring_mini_build_antes_do_fetch(self):
        self.assertTrue(MINI.is_file(), f"mini-build ausente: {MINI}")
        text = MINI.read_text()
        for name in ("check-rodin-bt-ext-disabled.py",
                     "check-rodin-connsys-disabled.py"):
            self.assertEqual(text.count(name), 1, name)
            self.assertLess(text.index(name),
                            text.index('git -C "$TREE" fetch'), name)

    def test_flips_reprovam(self):
        d, s, c = self.mod.MIRRORS
        cases = [
            (d, "CONFIG_BT_MTK=y\n"), (d, "CONFIG_BT_ATH3K=m\n"),
            (d, "CONFIG_BT_INTEL_PCIE=y\n"), (s, "CONFIG_BT_BREDR=y\n"),
            (c, "CONFIG_BT_HCIUART_AML=m\n"),
            (d, "CONFIG_BT_FUTURO_X9=y\n"),
            (d, "CONFIG_BT_MTKUART = m # trailing\n"),
            ("arch/arm64/configs/rodin-73-usb.config",
             "CONFIG_BT_QCOMSMD=y\n"),
        ]
        for rel, line in cases:
            with self.subTest(rel=rel, line=line.strip()):
                errs = self.mutated(rel, lambda t, l=line: t + l)
                self.assertTrue(any("ligado" in e for e in errs), errs)

    def test_pin_substring_nao_conta(self):
        d = self.mod.MIRRORS[0]
        errs = self.mutated(d, lambda t: t.replace(
            "# CONFIG_BT_MTK is not set",
            "# nota: # CONFIG_BT_MTK is not set (exemplo)"))
        self.assertTrue(any("BT_MTK" in e for e in errs), errs)

    def test_pin_removido_duplicado_espelho_ausente(self):
        d, s, c = self.mod.MIRRORS
        errs = self.mutated(s, lambda t: t.replace(
            "# CONFIG_BT_6LOWPAN is not set\n", ""))
        self.assertTrue(any("BT_6LOWPAN" in e for e in errs), errs)
        errs = self.mutated(c, lambda t: t + "# CONFIG_BT_BCM is not set\n")
        self.assertTrue(any("BT_BCM" in e and "2x" in e for e in errs), errs)
        texts = dict(self.texts)
        del texts[c]
        errs = self.mod.check_texts(texts)
        self.assertTrue(any("espelho ausente" in e for e in errs), errs)

    def test_contrabando_reprova(self):
        # vigia-1913 lane7: formas que o regex antigo deixava passar.
        d = self.mod.MIRRORS[0]
        for line in (" CONFIG_BT=y\n", "\tCONFIG_BT_MTK=m\n",
                     "CONFIG_BT_ATH3K=y#x\n", "CONFIG_BT_INTEL_PCIE=y;\n",
                     "export CONFIG_BT=y\n", 'CONFIG_BT="y"\n',
                     "CONFIG_BT=Y\n", "CONFIG_BT_FUTURO_X9=m # ok\n"):
            with self.subTest(line=line.strip()):
                errs = self.mutated(d, lambda t, l=line: t + l)
                self.assertTrue(any("ligado" in e for e in errs), errs)

    def test_wiring_morto_ou_skip_reprova(self):
        self.assertTrue(MINI.is_file(), f"mini-build ausente: {MINI}")
        text = MINI.read_text()
        self.assertEqual(self.mod.check_wiring(text), [])
        live = self.mod.WIRING_LINE
        for dead in (f"# {live}", f"{live} || true", f"{live} || :",
                     f"echo {live}", f"if false; then {live}; fi"):
            with self.subTest(dead=dead):
                errs = self.mod.check_wiring(text.replace(live, dead))
                self.assertTrue(errs, dead)
        dup = text.replace(live, live + "\n" + live)
        self.assertTrue(self.mod.check_wiring(dup))
        self.assertTrue(self.mod.check_wiring(
            text.replace(live + "\n", "")))

    def test_extras_fora_do_glob_reprovam_no_main(self):
        # Arquivo sem sufixo/.bak/subdir em configs/ nao era lido.
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            for rel in self.mod.MIRRORS:
                dst = root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / rel, dst)
            mini = root / self.mod.MINI_BUILD
            mini.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(MINI, mini)
            self.assertEqual(self.mod.main(["--root", str(root)]), 0)
            cfg = root / self.mod.CONFIGS_DIR
            (cfg / "contrabando").write_text("CONFIG_BT=y\n")
            self.assertNotEqual(self.mod.main(["--root", str(root)]), 0)
            (cfg / "contrabando").unlink()
            sub = cfg / "sub"
            sub.mkdir()
            (sub / "x.config.bak").write_text("CONFIG_BT_MTK=y\n")
            self.assertNotEqual(self.mod.main(["--root", str(root)]), 0)

    def test_vizinhos_sem_falso_positivo(self):
        d = self.mod.MIRRORS[0]
        errs = self.mutated(d, lambda t: t +
                            "CONFIG_BTRFS_FS=m\nCONFIG_BLK_WBT=y\n"
                            "# CONFIG_BLK_WBT_MQ is not set\n")
        self.assertEqual(errs, [])


if __name__ == "__main__":
    unittest.main()
