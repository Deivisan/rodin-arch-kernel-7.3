"""MTD/NAND fail-closed (NAO-FLASHABLE, HW=0).

Furo fechado: mini-build so conferia pin presente; apagar os
"# CONFIG_MTD* is not set" do defconfig passava verde. O checker
exige cada pin exatamente 1x e proibe a familia ligada em qualquer
config/fragmento e compatible MTD/NAND nos mt6899*.dts[i].
"""
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-mtd-nand-disabled.py"
spec = importlib.util.spec_from_file_location("mtd_checker", CHECKER)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def base():
    defconfig = (ROOT / mod.DEFCONFIG).read_text()
    configs = {p.name: p.read_text()
               for p in (ROOT / mod.CONFIGS_DIR).iterdir() if p.is_file()}
    dts = {p.name: p.read_text()
           for p in (ROOT / mod.DTS_DIR).glob("mt6899*.dts*")}
    return defconfig, configs, dts


class TestMtdNand(unittest.TestCase):
    def test_arvore_real_passa(self):
        self.assertEqual(mod.check(*base()), [])
        r = subprocess.run([sys.executable, str(CHECKER), "--root",
                            str(ROOT)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_negativos(self):
        defconfig, configs, dts = base()
        casos = []
        # pin apagado (o furo original) e pin duplicado
        casos.append((defconfig.replace(
            "# CONFIG_MTD is not set\n", ""), configs, dts))
        casos.append((defconfig + "# CONFIG_MTD is not set\n",
                      configs, dts))
        # ligado no defconfig / em fragmento / simbolo futuro MTD_*
        for linha in ("CONFIG_MTD=y", "CONFIG_MTD_RAW_NAND=m",
                      "CONFIG_MTD_NOVO_DRIVER=y", "CONFIG_SPI_MEM=y",
                      "CONFIG_UBIFS_FS=m"):
            c = dict(configs)
            c["rodin-73-x.config"] = linha + "\n"
            casos.append((defconfig, c, dts))
        # compatible NAND no DTS (comentario nao conta: ver positivo)
        d = dict(dts)
        d["mt6899-storage.dtsi"] += (
            '\nnand@0 { compatible = "jedec,spi-nor"; };\n')
        casos.append((defconfig, configs, d))
        # sem selo / sem arquivos conferidos
        casos.append((defconfig.replace("NAO-FLASHABLE", "X"),
                      configs, dts))
        casos.append((defconfig, {}, dts))
        casos.append((defconfig, configs, {}))
        for i, caso in enumerate(casos):
            self.assertTrue(mod.check(*caso), "caso %d passou" % i)

    def test_comentario_dts_nao_falso_positivo(self):
        defconfig, configs, dts = base()
        d = dict(dts)
        d["mt6899-storage.dtsi"] += '\n/* sem nand aqui */\n'
        self.assertEqual(mod.check(defconfig, configs, d), [])

    def test_mini_build_chama_checker(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-mtd-nand-disabled.py", mini)

    def test_root_inexistente_falha(self):
        with tempfile.TemporaryDirectory() as td:
            r = subprocess.run([sys.executable, str(CHECKER),
                                "--root", td], capture_output=True,
                               text=True)
            self.assertEqual(r.returncode, 1)


if __name__ == "__main__":
    unittest.main()
