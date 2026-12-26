#!/usr/bin/env python3
# Negativos do checker LED estrangeiro (lane 1897). NAO-FLASHABLE.
# Roda no mini-build pelo glob tests/test_73_real_*.py. Sem skip:
# arquivo ausente e FAIL, nao Skipped (anti-Skipped).
import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "led_ext", ROOT / "scripts/check-rodin-led-estrangeiro-disabled.py")
led = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(led)

BASE = "\n".join(f"# {s} is not set" for s in led.ESTRANGEIROS) + "\n"


def espelhos(tmp, overrides=None):
    """Arvore minima com os 3 espelhos; overrides: rel -> texto."""
    root = pathlib.Path(tmp)
    for rel in led.ESPELHOS:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text((overrides or {}).get(rel, BASE))
    return root


class LedEstrangeiro(unittest.TestCase):
    def test_base_passa(self):
        self.assertEqual(led.check_text(BASE), [])

    def test_repo_real_3_espelhos_passam(self):
        self.assertEqual(led.check_root(ROOT), [])

    def test_cada_espelho_mutado_reprova(self):
        # Mutacao provada espelho a espelho: pin apagado ou ligado
        # em qualquer um dos 3 (defconfig/seed/fragmento) reprova,
        # mesmo com os outros 2 intactos.
        for rel in led.ESPELHOS:
            for sym in led.ESTRANGEIROS:
                for bad in (BASE.replace(f"# {sym} is not set\n", ""),
                            BASE.replace(f"# {sym} is not set",
                                         f"{sym}=m"),
                            BASE.replace(f"# {sym} is not set",
                                         f"{sym}=y")):
                    with tempfile.TemporaryDirectory() as tmp:
                        root = espelhos(tmp, {rel: bad})
                        self.assertTrue(led.check_root(root),
                                        f"{rel} {sym}")

    def test_fragmento_estrangeiro_ligado_reprova(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = espelhos(tmp)
            frag = root / "arch/arm64/configs/rodin-73-outro.config"
            frag.write_text("CONFIG_LEDS_LM3692X=m\n")
            self.assertTrue(led.check_root(root))

    def test_espelho_ausente_reprova(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = espelhos(tmp)
            (root / led.ESPELHOS[1]).unlink()  # seed some = orfao
            self.assertTrue(led.check_root(root))

    def test_substring_comentario_e_sufixo_nao_reprovam(self):
        # Regressao do `sym in line` da 1828: comentario citando o
        # simbolo e simbolo com sufixo nao sao o simbolo exato.
        text = BASE + "# CONFIG_LEDS_LM3692X removido na lane 1897\n"
        text += "# nota: CONFIG_LEDS_PCA9532=m era estrangeiro\n"
        text += "CONFIG_LEDS_LM3692X_EXTRA=m\n"
        self.assertEqual(led.check_text(text), [])

    def test_duplicado_e_malformado_reprovam(self):
        sym = led.ESTRANGEIROS[0]
        self.assertTrue(led.check_text(BASE + f"# {sym} is not set\n"))
        self.assertTrue(led.check_text(
            BASE.replace(f"# {sym} is not set", f"#{sym} is not set")))
        self.assertTrue(led.check_text(BASE + f"{sym}=n\n"))
        self.assertTrue(led.check_text(
            BASE.replace(f"# {sym} is not set",
                         f"# {sym} is not set extra")))
        self.assertTrue(led.check_text(
            BASE.replace(f"# {sym} is not set", f"{sym} =m")))

    def test_resolvido_default_select_reprova(self):
        # .config pos-olddefconfig: ausente e off, mas default/select
        # ressuscitando =y/=m reprova mesmo sem linha no defconfig.
        self.assertEqual(
            led.check_text("CONFIG_LEDS_GPIO=y\n",
                           pin_obrigatorio=False), [])
        for sym in led.ESTRANGEIROS:
            self.assertTrue(led.check_text(
                f"{sym}=y\n", pin_obrigatorio=False), sym)

    def test_aw21024_fora_do_escopo(self):
        # 1773 liga =m com no disabled; aqui nem exige nem proibe.
        self.assertEqual(
            led.check_text(BASE + "CONFIG_LEDS_AW21024=m\n"), [])


if __name__ == "__main__":
    unittest.main()
