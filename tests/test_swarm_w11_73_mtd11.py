"""Testes w11-73-mtd11: MTD null x UFS block, fail-closed, HW=0.

unittest.TestCase (nao pytest-style): roda com
``python3 -m unittest tests.test_swarm_w11_73_mtd11`` ou direto.
Nada aqui abre dispositivo nem executa operacao do manifesto.
"""
import copy
import json
import pathlib
import subprocess
import sys
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
LANE = RAIZ / "lab/swarm/w11-73-mtd11"
FIX = LANE / "fixtures"
sys.path.insert(0, str(LANE))
from mtd11_checker import validar  # noqa: E402
from mtd11_matrix import FORBIDDEN_OPS  # noqa: E402


def _fixture(nome):
    return json.loads((FIX / f"{nome}.json").read_text(encoding="utf-8"))


def _base():
    return _fixture("pass-base-ufs-block-mtd-null")


class TestMtd11Fixtures(unittest.TestCase):
    def test_todas_fixtures_conformes(self):
        arquivos = sorted(FIX.glob("*.json"))
        self.assertGreaterEqual(len(arquivos), 16)
        for f in arquivos:
            erros = validar(json.loads(f.read_text(encoding="utf-8")))
            self.assertEqual(not erros, f.name.startswith("pass-"),
                             (f.name, erros))

    def test_contagem_negativos_minima(self):
        nomes = [f.name for f in FIX.glob("*.json")]
        self.assertGreaterEqual(
            sum(n.startswith("fail-") for n in nomes), 12)
        self.assertGreaterEqual(
            sum(n.startswith("pass-") for n in nomes), 1)

    def test_pass_sempre_nao_flashable_hw0(self):
        for f in FIX.glob("pass-*.json"):
            m = json.loads(f.read_text(encoding="utf-8"))
            self.assertIs(m["nao_flashable"], True)
            self.assertIs(m["flashable"], False)
            self.assertIs(m["authorizes"], False)
            self.assertIs(m["authorizes_erase"], False)
            self.assertIs(m["authorizes_write"], False)
            self.assertEqual(m["hw_evidence"], 0)


class TestMtd11PresencaNull(unittest.TestCase):
    def test_presenca_null_exata_passa(self):
        m = _base()
        self.assertIsNone(m["storage"]["mtd_presence"])
        self.assertEqual(validar(m), [])

    def test_falsy_nao_substitui_null(self):
        for valor in (False, 0, "", "absent", "none", {}, []):
            m = _base()
            m["storage"]["mtd_presence"] = valor
            self.assertTrue(validar(m), valor)

    def test_ubi_e_mtdblock_tambem_null(self):
        for campo in ("ubi_presence", "mtdblock_presence"):
            m = _base()
            m["storage"][campo] = True
            self.assertTrue(validar(m), campo)

    def test_config_mtd_null_e_ufs_presente(self):
        for campo in ("CONFIG_MTD", "CONFIG_MTD_BLOCK",
                      "CONFIG_MTD_UBI"):
            for valor in ("y", "m", "n"):
                m = _base()
                m["config"][campo] = valor
                self.assertTrue(validar(m), (campo, valor))
        m = _base()
        m["config"]["CONFIG_SCSI_UFS_MEDIATEK"] = None
        self.assertTrue(validar(m))

    def test_contagens_mtd_zero_estrito(self):
        for campo in ("mtd_device_count", "mtd_partition_count"):
            for valor in (1, -1, False, 0.0, "0"):
                m = _base()
                m["storage"][campo] = valor
                self.assertTrue(validar(m), (campo, valor))


class TestMtd11ModeloUfsBlock(unittest.TestCase):
    def test_primario_nao_ufs_reprova(self):
        for kind in ("mtd", "nand", "nor", "emmc_block", "sd_block"):
            m = _base()
            m["storage"]["primary_kind"] = kind
            self.assertTrue(validar(m), kind)

    def test_driver_e_classe_errados_reprovam(self):
        m = _base()
        m["storage"]["host_driver"] = "mtk-nand"
        self.assertTrue(validar(m))
        m = _base()
        m["storage"]["block_class"] = "mtdblock"
        self.assertTrue(validar(m))

    def test_particao_kind_mtd_reprova(self):
        m = _base()
        m["partitions"][0]["kind"] = "mtd_partition"
        self.assertTrue(validar(m))

    def test_geometria_mtd_proibida(self):
        for chave in ("erasesize", "writesize", "oobsize", "peb_size"):
            m = _base()
            m["partitions"][0][chave] = 131072
            self.assertTrue(validar(m), chave)


class TestMtd11ZeroEraseWrite(unittest.TestCase):
    def test_contadores_zero_exato(self):
        for campo in ("erase_ops", "write_ops", "discard_ops",
                      "format_ops"):
            for valor in (1, -1, False, 0.0):
                m = _base()
                m["counters"][campo] = valor
                self.assertTrue(validar(m), (campo, valor))

    def test_ops_proibidas_reprovam(self):
        for op in sorted(FORBIDDEN_OPS):
            m = _base()
            m["operations"] = [{"op": op, "target_kind": "ufs_block",
                                "mode": "ro"}]
            self.assertTrue(validar(m), op)

    def test_op_alvo_mtd_e_modo_rw_reprovam(self):
        m = _base()
        m["operations"][0]["target_kind"] = "mtd"
        self.assertTrue(validar(m))
        m = _base()
        m["operations"][0]["mode"] = "rw"
        self.assertTrue(validar(m))

    def test_sem_caminho_nem_conteudo(self):
        for chave, valor in (("path", "/dev/mtd0"),
                             ("device_path", "/dev/block/sda"),
                             ("content", "x"), ("serial", "x"),
                             ("command", "flash_erase")):
            m = _base()
            m["operations"][0][chave] = valor
            self.assertTrue(validar(m), chave)


class TestMtd11FailClosed(unittest.TestCase):
    def test_tipos_e_ausencias(self):
        self.assertTrue(validar(None))
        self.assertTrue(validar([]))
        self.assertTrue(validar({}))
        m = _base()
        del m["storage"]
        self.assertTrue(validar(m))
        m = _base()
        m["extra"] = 1
        self.assertTrue(validar(m))

    def test_authorizes_e_flashable_estritos(self):
        for campo in ("flashable", "authorizes", "authorizes_flash",
                      "authorizes_write", "authorizes_erase"):
            for valor in (True, 0, "false", None):
                m = _base()
                m[campo] = valor
                self.assertTrue(validar(m), (campo, valor))

    def test_hw_e_proveniencia(self):
        m = _base()
        m["hw_evidence"] = True
        self.assertTrue(validar(m))
        m = _base()
        m["source"] = "declared_model"  # synthetic segue true
        self.assertTrue(validar(m))

    def test_duplicadas_reprovam(self):
        m = _base()
        m["operations"].append(copy.deepcopy(m["operations"][0]))
        self.assertTrue(validar(m))
        m = _base()
        m["partitions"].append(copy.deepcopy(m["partitions"][0]))
        self.assertTrue(validar(m))

    def test_cli_exit_codes(self):
        checker = str(LANE / "mtd11_checker.py")
        ok = subprocess.run(
            [sys.executable, checker,
             str(FIX / "pass-base-ufs-block-mtd-null.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        ruim = subprocess.run(
            [sys.executable, checker,
             str(FIX / "fail-op-flash-erase.json")],
            capture_output=True, text=True)
        self.assertEqual(ruim.returncode, 1, ruim.stdout + ruim.stderr)
        ilegivel = subprocess.run(
            [sys.executable, checker, str(FIX / "nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(ilegivel.returncode, 2)


if __name__ == "__main__":
    unittest.main()
