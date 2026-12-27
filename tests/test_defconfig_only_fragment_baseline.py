"""Negativo: simbolo so-no-fragmento fora do baseline exato.

Antes so era contado (proposta nao consolidada): typo/unknown
so-no-fragmento, espelho de dono unico renomeado e flip n->y da
proposta conhecida passavam no fonte-unica e no caca2 -- kconfig
descarta desconhecido em silencio. Baseline medido: 3 simbolos,
4 ocorrencias, todos n. HW=0, NAO-FLASHABLE.
"""
import importlib.util
import pathlib
import shutil
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = "arch/arm64/configs"
spec = importlib.util.spec_from_file_location(
    "fonte_unica", ROOT / "scripts/check-defconfig-fonte-unica.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def mutant(mutate):
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        shutil.copytree(ROOT / CFG, root / CFG)
        mutate(root / CFG)
        return gate.audit(root)[0]


def append(name, text):
    def f(cfg):
        with open(cfg / name, "a") as fh:
            fh.write(text)
    return f


class TestOnlyFragmentBaseline(unittest.TestCase):
    def test_real_limpo_passa(self):
        findings, stats = gate.audit(ROOT)
        self.assertEqual(findings, [])
        self.assertEqual(len(stats["only_fragment"]), 4)

    def test_typo_espelho_falha(self):
        f = mutant(append("rodin-73-usb.config", "CONFIG_USBB=m\n"))
        self.assertTrue(any("so-no-fragmento" in x for x in f), f)

    def test_unknown_ligado_falha(self):
        f = mutant(append("rodin-73-usb.config",
                          "CONFIG_TOUCHSCREN_GOODIX=y\n"))
        self.assertTrue(any("so-no-fragmento" in x for x in f), f)

    def test_typo_valor_string_falha(self):
        f = mutant(append("rodin-73-usb.config",
                          'CONFIG_NR_CPUSS="oito"\n'))
        self.assertTrue(any("so-no-fragmento" in x for x in f), f)

    def test_renomear_espelho_dono_unico_falha(self):
        # Espelho (em 1 fragmento, presente no defconfig) escolhido
        # em runtime p/ nao nomear pin do censo neste teste.
        findings = []
        defc = dict(gate.parse(
            (ROOT / CFG / "rodin_defconfig").read_text(), "d",
            findings))
        owners = {}
        for frag in sorted((ROOT / CFG).glob("rodin-73-*.config")):
            for sym, val in gate.parse(frag.read_text(), frag.name,
                                       findings):
                owners.setdefault(sym, []).append((frag.name, val))
        sym, (frag_name, val) = next(
            (s, o[0]) for s, o in sorted(owners.items())
            if len(o) == 1 and s in defc and o[0][1] in ("y", "m"))
        def rename(cfg):
            p = cfg / frag_name
            p.write_text(p.read_text().replace(
                f"{sym}={val}\n", f"{sym}X={val}\n", 1))
        f = mutant(rename)
        self.assertTrue(any("so-no-fragmento" in x for x in f), f)

    def test_flip_baseline_n_para_y_falha(self):
        def flip(cfg):
            p = cfg / "rodin-73-modem-ccci-skeleton.config"
            p.write_text(p.read_text().replace(
                "# CONFIG_MTK_CCCI_MT6899 is not set",
                "CONFIG_MTK_CCCI_MT6899=y"))
        f = mutant(flip)
        self.assertTrue(any("so-no-fragmento" in x for x in f), f)

    def test_baseline_sumiu_falha(self):
        def drop(cfg):
            p = cfg / "rodin-73-modem-ccci-skeleton.config"
            p.write_text(p.read_text().replace(
                "# CONFIG_MTK_CCCI_MT6899 is not set\n", ""))
        f = mutant(drop)
        self.assertTrue(any("baseline sumiu" in x for x in f), f)


if __name__ == "__main__":
    unittest.main()
