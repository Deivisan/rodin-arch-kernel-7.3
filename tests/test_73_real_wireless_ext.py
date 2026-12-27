"""WLAN estrangeiro fail-closed (NAO-FLASHABLE, HW=0).

Sem skip: arquivo ausente e FAIL, nao guarda de papel (guarda245).
Mutacoes rodam em memoria sobre check_texts(); o estado real da
arvore tem que passar e o mini-build tem que chamar o checker
(checker orfao nao guarda nada, lanes 1761/1824).
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-wireless-ext-disabled.py"
MINI = ROOT / "scripts/ci/mini-build.sh"
CONFIGS = ROOT / "arch/arm64/configs"


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "check_wireless_ext", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def real_texts():
    texts = {}
    for cfg in sorted(CONFIGS.iterdir()):
        if cfg.is_file() and (cfg.suffix == ".config"
                              or cfg.name == "rodin_defconfig"):
            texts[f"arch/arm64/configs/{cfg.name}"] = cfg.read_text()
    return texts


class TestWirelessExt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Ausente = erro de verdade, nunca skip.
        assert CHECKER.is_file(), f"checker ausente: {CHECKER}"
        assert MINI.is_file(), f"mini-build ausente: {MINI}"
        cls.chk = load_checker()
        cls.texts = real_texts()
        for rel in cls.chk.MIRRORS:
            assert rel in cls.texts, f"espelho ausente: {rel}"

    def mutated(self, rel, fn):
        texts = dict(self.texts)
        texts[rel] = fn(texts[rel])
        return self.chk.check_texts(texts)

    def test_estado_real_passa(self):
        self.assertEqual(self.chk.check_texts(self.texts), [])
        self.assertEqual(len(self.chk.PINNED), 82)
        self.assertEqual(len(set(self.chk.PINNED)), 82)

    def test_mini_build_chama_checker_uma_vez(self):
        text = MINI.read_text()
        call = ('python3 "$ROOT/scripts/'
                'check-rodin-wireless-ext-disabled.py" "$ROOT"')
        self.assertEqual(text.count(call), 1)
        # Antes do fetch/build: falhar cedo, sem gastar CI.
        self.assertLess(text.index(call), text.index("git -C \"$TREE\""))

    def test_flip_filho_em_fragmento_reprova(self):
        rel = "arch/arm64/configs/rodin-73-usb.config"
        errs = self.mutated(rel, lambda t: t + "CONFIG_ATH9K=m\n")
        self.assertTrue(any("ATH9K" in e for e in errs), errs)

    def test_flip_futuro_e_formatos_reprovam(self):
        rel = self.chk.MIRRORS[0]
        for line in ("CONFIG_ATH13K=m", "CONFIG_RTW90=y",
                     "CONFIG_MT7997E=m", "CONFIG_IWLWIFI = m",
                     "CONFIG_BRCMFMAC=m # wifi", "CONFIG_MT7921E=y"):
            errs = self.mutated(rel, lambda t, ln=line: t + ln + "\n")
            self.assertTrue(errs, line)

    def test_pin_substring_nao_conta(self):
        rel = self.chk.MIRRORS[1]
        errs = self.mutated(rel, lambda t: t.replace(
            "# CONFIG_ATH9K is not set",
            "# nota: # CONFIG_ATH9K is not set (exemplo)"))
        self.assertTrue(any("ATH9K" in e for e in errs), errs)

    def test_pin_removido_ou_duplicado_reprova(self):
        rel = self.chk.MIRRORS[2]
        errs = self.mutated(rel, lambda t: t.replace(
            "# CONFIG_MT76x0U is not set\n", ""))
        self.assertTrue(any("MT76x0U" in e for e in errs), errs)
        errs = self.mutated(
            rel, lambda t: t + "# CONFIG_IWLWIFI is not set\n")
        self.assertTrue(any("duplicado" in e for e in errs), errs)

    def test_espelho_ausente_reprova_sem_skip(self):
        texts = dict(self.texts)
        del texts[self.chk.MIRRORS[1]]
        self.assertTrue(self.chk.check_texts(texts))

    def test_vizinhos_reais_sem_falso_positivo(self):
        rel = self.chk.MIRRORS[0]
        extra = ("CONFIG_USB_RTL8152=m\nCONFIG_BTRFS_FS=m\n"
                 "# CONFIG_MTD_NAND_BRCMNAND is not set\n"
                 "CONFIG_WWAN=m\n")
        self.assertEqual(self.mutated(rel, lambda t: t + extra), [])


if __name__ == "__main__":
    unittest.main()
