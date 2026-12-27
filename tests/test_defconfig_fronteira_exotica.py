"""Negativo: fronteira exotica no defconfig (caca5 lane02).

splitlines() separa em \\f \\v \\x85 \\x1c-\\x1e U+2028/29 e \\r;
o kconfig (fgets por \\n, unset com strcmp exato "is not set\\n")
le uma linha so e ignora o pin. Antes do guard, dois unset
juntados por \\f creditavam pin "n" na fonte-unica, no censo e
no roundtrip (so o \\r era barrado, e so no roundtrip) e nenhum
no kconfig -- default religa com CI verde. HW=0, NAO-FLASHABLE.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FONTE = load("rodin_defconfig_parse", "scripts/rodin_defconfig_parse.py")
CENSO = load("censo", "scripts/check-rodin-defconfig-censo-total.py")
RT = load("rt", "scripts/check-rodin-defconfig-roundtrip.py")

# simbolos ja nomeados fora daqui: nomear orfao do censo em tests/
# o tiraria do EXPECTED (censo-velho) sem cobertura real
LIMPO = "# CONFIG_PINCTRL_MT6899 is not set\nCONFIG_ARCH_MEDIATEK=y\n"
SEPS = {"FF": "\x0c", "VT": "\x0b", "NEL": "\x85", "FS": "\x1c",
        "GS": "\x1d", "RS": "\x1e", "CR": "\r",
        "U2028": "\u2028", "U2029": "\u2029"}


def findings_all(texto):
    f1, f2, f3 = [], [], set()
    FONTE.parse(texto, "x", f1)
    CENSO.parse(texto, "x", f2)
    RT.parse(texto, "x", f3)
    return f1, f2, f3


class TestFronteiraExotica(unittest.TestCase):
    def test_limpo_sem_finding(self):
        self.assertEqual(findings_all(LIMPO), ([], [], set()))

    def test_unset_juntado_por_exotico_falha_nos_tres(self):
        for nome, sep in SEPS.items():
            texto = ("# CONFIG_PINCTRL_MT6899 is not set" + sep
                     + "# CONFIG_ARCH_MEDIATEK is not set\n")
            f1, f2, f3 = findings_all(texto)
            self.assertTrue(f1, nome)
            self.assertTrue(f2, nome)
            self.assertTrue(f3, nome)

    def test_set_juntado_por_ff_falha(self):
        texto = "CONFIG_ARCH_MEDIATEK=y\x0cCONFIG_PINCTRL_MT6899=y\n"
        f1, f2, f3 = findings_all(texto)
        self.assertTrue(f1 and f2 and f3)

    def test_bom_inicio_falha_nos_tres(self):
        f1, f2, f3 = findings_all("\ufeff" + LIMPO)
        self.assertTrue(f1 and f2 and f3)

    def test_censo_audit_mutante_ff_falha(self):
        # Pin orfao do EXPECTED juntado por \f no defconfig+seed:
        # audit tem de FAILar (antes: PASS, pin so existia p/ o
        # splitlines).
        def render(pins):
            return "".join(f"# {s} is not set\n" if v == "n"
                           else f"{s}={v}\n" for s, v in pins.items())
        # orfao escolhido em runtime, sem nomear literal (censo-velho)
        sym = sorted(s for s, v in CENSO.EXPECTED.items() if v == "n")[0]
        texto = render(CENSO.EXPECTED).replace(
            f"# {sym} is not set\n", f"# {sym} is not set\x0c", 1)
        self.assertIn("\x0c", texto)
        files = {f"{CENSO.CFG}/rodin_defconfig": texto,
                 f"{CENSO.CFG}/seed-off.config": texto}
        self.assertTrue(any("fronteira exotica" in f
                            for f in CENSO.audit(files)))


if __name__ == "__main__":
    unittest.main()
