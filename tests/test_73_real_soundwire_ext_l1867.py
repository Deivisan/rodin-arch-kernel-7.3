"""Lane1867: SoundWire estrangeiro residual off (NAO-FLASHABLE, HW=0).

Sem no DTS nem provider MT6899: bus CONFIG_SOUNDWIRE + master QCOM +
codecs WCD937X/WCD939X_SDW e WSA881X/883X/884X (estes sem "_SDW" no
nome, escapam de busca por substring) vinham =m do seed em
rodin_defconfig e seed-off.config. O checker roundtrip so flagrava
WCD/WSA como divida conhecida; SOUNDWIRE/QCOM nem prefixo tinham, e
o mini-build nao conferia o .config resolvido. Zero playback.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = [ROOT / "arch/arm64/configs/rodin_defconfig",
           ROOT / "arch/arm64/configs/seed-off.config"]
MINI = ROOT / "scripts/ci/mini-build.sh"
CHECKER = ROOT / "scripts/check-rodin-defconfig-roundtrip.py"
SYMS = ("CONFIG_SOUNDWIRE", "CONFIG_SOUNDWIRE_QCOM",
        "CONFIG_SND_SOC_WCD937X_SDW", "CONFIG_SND_SOC_WCD939X_SDW",
        "CONFIG_SND_SOC_WSA881X", "CONFIG_SND_SOC_WSA883X",
        "CONFIG_SND_SOC_WSA884X")


def pin_ok(text, sym):
    # Linha exata unica: pin em comentario/duplicado nao conta.
    return text.splitlines().count(f"# {sym} is not set") == 1


class TestSoundwireExtL1867(unittest.TestCase):
    def test_pins_off_exatos_defconfig_e_seed(self):
        for cfg in CONFIGS:
            text = cfg.read_text()
            for sym in SYMS:
                self.assertTrue(pin_ok(text, sym), f"{cfg.name}: {sym}")
                self.assertNotIn(f"{sym}=y", text)
                self.assertNotIn(f"{sym}=m", text)

    def test_mini_build_guarda_resolvido(self):
        text = MINI.read_text()
        for sym in SYMS:
            self.assertIn(sym, text)
        self.assertIn('grep -qxE "$sym=[ym]" "$OUT/.config"', text)
        self.assertIn("SoundWire estrangeiro ligado", text)

    def test_checker_prefixo_e_divida_quitada(self):
        spec = importlib.util.spec_from_file_location("roundtrip", CHECKER)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertIn("SOUNDWIRE", mod.FOREIGN_PREFIXES)
        for sym in SYMS[2:]:
            self.assertFalse(any(sym[7:] in d for d in mod.DEBT), sym)
        findings = set()
        mod.check_actuation(
            {"SOUNDWIRE": "m", "SOUNDWIRE_QCOM": "y",
             "SND_SOC_WSA881X": "m"}, "rodin_defconfig", findings)
        self.assertEqual(len(findings), 3, findings)

    def test_mutacoes_falham(self):
        base = "\n".join(f"# {s} is not set" for s in SYMS)
        self.assertTrue(all(pin_ok(base, s) for s in SYMS))
        fake = base.replace("# CONFIG_SOUNDWIRE is not set",
                            "# ver # CONFIG_SOUNDWIRE is not set aqui")
        self.assertFalse(pin_ok(fake, "CONFIG_SOUNDWIRE"))
        dup = base + "\n# CONFIG_SOUNDWIRE_QCOM is not set"
        self.assertFalse(pin_ok(dup, "CONFIG_SOUNDWIRE_QCOM"))
        on = base.replace("# CONFIG_SND_SOC_WSA884X is not set",
                          "CONFIG_SND_SOC_WSA884X=m")
        self.assertFalse(pin_ok(on, "CONFIG_SND_SOC_WSA884X"))


if __name__ == "__main__":
    unittest.main()
