"""Lane 06: fonte unica clk/pinctrl/eint = rodin_defconfig.

Uso: RODIN_ROOT=<worktree> python3 test_06_defconfig_fonte_unica.py
NAO-FLASHABLE, HW=0. Provider de boot built-in (=y, nunca =m).
"""
import os
import pathlib
import re
import unittest

ROOT = pathlib.Path(os.environ.get(
    "RODIN_ROOT",
    pathlib.Path(__file__).resolve().parents[1]))
CFG = ROOT / "arch/arm64/configs"


class TestFonteUnica(unittest.TestCase):
    def test_defconfig_builtin(self):
        t = (CFG / "rodin_defconfig").read_text()
        for sym in ("COMMON_CLK_MT6899", "PINCTRL_MT6899"):
            self.assertIn(f"CONFIG_{sym}=y", t)
            self.assertNotIn(f"CONFIG_{sym}=m", t)
        # Promptless: so via select, nunca linha direta.
        self.assertNotIn("CONFIG_COMMON_CLK_MEDIATEK=", t)
        # EINT data-only builtin via select do PINCTRL (sem
        # depends EINT_MTK: bool inalcancavel nao compilava).
        self.assertIn("CONFIG_EINT_MTK_MT6899=y", t)
        self.assertNotIn("CONFIG_EINT_MTK_MT6899=m", t)

    def test_sem_fragmento_duplicado(self):
        for frag in ("rodin-73-clk-mt6899.config",
                     "rodin-73-pinctrl.config",
                     "rodin-73-gpio-eint.config",
                     "rodin-clocks.config"):
            self.assertFalse((CFG / frag).exists(), frag)

    def test_kconfig_select_e_builtin(self):
        clk = (ROOT / "drivers/clk/mediatek/Kconfig.mt6899").read_text()
        for sel in ("COMMON_CLK_MEDIATEK", "COMMON_CLK_MEDIATEK_FHCTL"):
            self.assertIn(f"select {sel}", clk)
        pin = (ROOT / "drivers/pinctrl/mediatek/Kconfig.mt6899").read_text()
        self.assertNotIn("Say M if unsure", pin)
        self.assertIn("select EINT_MTK_MT6899", pin)
        self.assertNotIn("\tdepends on EINT_MTK\n", pin)



# --- parser estrito + mutantes (revisao 28/12) ---------------------
# As assertIn/assertNotIn acima sao substring: "# CONFIG_X=y",
# duplicado, sufixo, select comentado/condicional e fragmento novo
# passavam verdes. O parser estrito exige linha inteira, exatamente
# 1 vez, select incondicional e nenhum fragmento *.config redefine.
SYMS_Y = ("COMMON_CLK_MT6899", "PINCTRL_MT6899", "EINT_MTK_MT6899")
SELECTS = {"clk": ("COMMON_CLK_MEDIATEK", "COMMON_CLK_MEDIATEK_FHCTL"),
           "pin": ("EINT_MTK_MT6899",)}


def erros_defconfig(texto):
    erros = []
    linhas = texto.splitlines()
    for sym in SYMS_Y:
        exatas = [ln for ln in linhas if ln == f"CONFIG_{sym}=y"]
        if len(exatas) != 1:
            erros.append(f"{sym}: {len(exatas)} linha(s) exata(s) =y")
        if any(re.match(rf"CONFIG_{sym}=", ln) and ln != f"CONFIG_{sym}=y"
               for ln in linhas):
            erros.append(f"{sym}: atribuicao != =y")
    if any(re.match(r"CONFIG_COMMON_CLK_MEDIATEK=", ln) for ln in linhas):
        erros.append("COMMON_CLK_MEDIATEK: linha direta (promptless)")
    return erros


def erros_kconfig(texto, selects):
    # select real: indentado, linha inteira, incondicional.
    # Comentario (# select...), help e 'select X if Y' nao contam.
    return [f"select {sel}: ausente/condicional/comentado"
            for sel in selects
            if not re.search(rf"(?m)^\tselect {sel}$", texto)]


def erros_fragmentos(fragmentos):
    """fragmentos: {nome: texto}. Qualquer *.config, nao so 4 nomes.

    Repetir "=y" exato e legitimo (espelho/seed com checker proprio:
    seed-off, clk-ext, apmixedsys, pinctrl-gpio, objetos-orfaos);
    o que reprova e rebaixar o provider: =m, =n ou "is not set"
    em fragmento qualquer, mesmo renomeado."""
    erros = []
    for nome, texto in fragmentos.items():
        for sym in SYMS_Y:
            for ln in texto.splitlines():
                if ln == f"# CONFIG_{sym} is not set":
                    erros.append(f"{nome}: desliga {sym}")
                elif re.match(rf"CONFIG_{sym}=", ln) and \
                        ln != f"CONFIG_{sym}=y":
                    erros.append(f"{nome}: rebaixa {sym}: {ln}")
    return erros


def _passa_substring(t):
    """Logica antiga (substring), p/ provar a evasao dos mutantes."""
    return (all(f"CONFIG_{s}=y" in t and f"CONFIG_{s}=m" not in t
                for s in SYMS_Y[:2])
            and "CONFIG_COMMON_CLK_MEDIATEK=" not in t
            and "CONFIG_EINT_MTK_MT6899=y" in t
            and "CONFIG_EINT_MTK_MT6899=m" not in t)


_BOM = "".join(f"CONFIG_{s}=y\n" for s in SYMS_Y)
_CLK_BOM = "\tselect COMMON_CLK_MEDIATEK\n\tselect COMMON_CLK_MEDIATEK_FHCTL\n"
_PIN_BOM = "\tselect EINT_MTK_MT6899\n"


class TestFonteUnicaEstrita(unittest.TestCase):
    def test_arvore_real_estrito(self):
        self.assertEqual(
            erros_defconfig((CFG / "rodin_defconfig").read_text()), [])
        self.assertEqual(erros_kconfig(
            (ROOT / "drivers/clk/mediatek/Kconfig.mt6899").read_text(),
            SELECTS["clk"]), [])
        self.assertEqual(erros_kconfig(
            (ROOT / "drivers/pinctrl/mediatek/Kconfig.mt6899").read_text(),
            SELECTS["pin"]), [])
        frags = {p.name: p.read_text() for p in CFG.glob("*.config")}
        self.assertTrue(frags, "sem fragmentos *.config na arvore")
        self.assertEqual(erros_fragmentos(frags), [])

    def test_positivo_passa_estrito(self):
        self.assertEqual(erros_defconfig(_BOM), [])
        self.assertEqual(erros_kconfig(_CLK_BOM, SELECTS["clk"]), [])
        self.assertEqual(erros_kconfig(_PIN_BOM, SELECTS["pin"]), [])
        self.assertEqual(
            erros_fragmentos({"outro.config": "CONFIG_PM=y\n"}), [])

    def test_mutante_comentado_passa_substring_reprova_estrito(self):
        mau = _BOM.replace("CONFIG_COMMON_CLK_MT6899=y",
                           "# CONFIG_COMMON_CLK_MT6899=y")
        self.assertTrue(_passa_substring(mau), "evasao nao reproduziu")
        self.assertNotEqual(erros_defconfig(mau), [])

    def test_mutante_duplicado_e_sufixo(self):
        mau = _BOM + "CONFIG_PINCTRL_MT6899=y\n"
        self.assertTrue(_passa_substring(mau))
        self.assertNotEqual(erros_defconfig(mau), [])
        mau2 = _BOM.replace("CONFIG_EINT_MTK_MT6899=y",
                            "CONFIG_EINT_MTK_MT6899=y # via select?")
        self.assertTrue(_passa_substring(mau2))
        self.assertNotEqual(erros_defconfig(mau2), [])

    def test_mutante_select_comentado_ou_condicional(self):
        for mau in ("#\tselect COMMON_CLK_MEDIATEK\n"
                    "\tselect COMMON_CLK_MEDIATEK_FHCTL\n",
                    "\tselect COMMON_CLK_MEDIATEK if BROKEN\n"
                    "\tselect COMMON_CLK_MEDIATEK_FHCTL\n"):
            self.assertIn("select COMMON_CLK_MEDIATEK", mau)
            self.assertNotEqual(erros_kconfig(mau, SELECTS["clk"]), [])

    def test_mutante_fragmento_renomeado(self):
        frags = {"rodin-clk-novo.config": "CONFIG_COMMON_CLK_MT6899=m\n"}
        self.assertNotEqual(erros_fragmentos(frags), [])
        frags = {"novo.config": "# CONFIG_PINCTRL_MT6899 is not set\n"}
        self.assertNotEqual(erros_fragmentos(frags), [])
        # espelho =y exato nao e rebaixamento: passa
        frags = {"espelho.config": "CONFIG_COMMON_CLK_MT6899=y\n"}
        self.assertEqual(erros_fragmentos(frags), [])


if __name__ == "__main__":
    unittest.main()
