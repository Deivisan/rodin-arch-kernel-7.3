"""Testes da lane w14-73-f2fs14 (F2FS vs rootfs RO/erofs9).

Offline, fail-closed: NAO-FLASHABLE, HW=0, authorizes=false, sem
mount/format alegado, zero escrita em UFS. So esta lane e exercitada.
"""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w14-73-f2fs14"
sys.path.insert(0, str(LANE))

from f2fs14_checker import carregar, token_perigoso, validar  # noqa: E402
from f2fs14_gen_fixtures import arquivos, fixtures, matriz  # noqa: E402
from f2fs14_slots import DECISOES, REGISTRO, SLOTS  # noqa: E402


def _cli(caminho):
    return subprocess.run(
        [sys.executable, "-B", str(LANE / "f2fs14_checker.py"),
         str(caminho)],
        capture_output=True, text=True)


class TestF2fs14(unittest.TestCase):
    def test_matriz_valida_blocked(self):
        doc = matriz()
        self.assertEqual(validar(doc), [])
        self.assertEqual(doc["verdict"], "BLOCKED")
        self.assertIs(doc["authorizes"], False)
        self.assertIs(doc["flashable"], False)
        self.assertEqual(doc["hw_executado"], 0)
        self.assertTrue(all(g == "NAO-RODADO"
                            for g in doc["gates"].values()))

    def test_relacao_rootfs_erofs_ro(self):
        d = matriz()["desenho"]["decisoes"]
        self.assertEqual(d["rootfs_fs"], "erofs")
        self.assertEqual(d["rootfs_modo"], "ro")
        self.assertIs(d["f2fs_como_rootfs"], False)

    def test_overlay_upper_tmpfs_nao_f2fs(self):
        d = matriz()["desenho"]["decisoes"]
        self.assertEqual(d["overlay_upper"], "tmpfs")
        self.assertIs(d["f2fs_como_overlay_upper"], False)
        self.assertEqual(d["f2fs_papel_candidato"],
                         "dados-persistentes-futuro")
        self.assertIs(d["f2fs_adotado_agora"], False)

    def test_sem_mount_format_zero_escrita(self):
        d = matriz()["desenho"]["decisoes"]
        self.assertIs(d["mount_alegado"], False)
        self.assertIs(d["format_alegado"], False)
        self.assertEqual(d["writes_ufs"], 0)
        self.assertIs(type(d["writes_ufs"]), int)
        for k in ("trim", "discard", "gc_em_ufs"):
            self.assertIs(d[k], False, k)

    def test_slots_null_honesto_15(self):
        slots = matriz()["desenho"]["slots"]
        self.assertGreaterEqual(len(slots), 12)
        self.assertEqual([s["slot"] for s in slots], list(SLOTS))
        self.assertTrue(all(s["valor"] is None for s in slots))
        self.assertIsNone(matriz()["desenho"]["proveniencia"])

    def test_fixtures_quantidade_e_pass(self):
        fx = fixtures()
        self.assertGreaterEqual(len(fx), 12)
        for nome, doc in fx.items():
            if nome.startswith("pass-"):
                self.assertEqual(validar(doc), [], nome)
                self.assertIsNone(token_perigoso(doc), nome)

    def test_fixtures_fail_reprovam(self):
        for nome, doc in fixtures().items():
            if nome.startswith("fail-"):
                self.assertTrue(validar(doc) or token_perigoso(doc), nome)

    def test_desvios_centrais_reprovam(self):
        for mut in (
                lambda d: d["desenho"]["decisoes"].update(
                    f2fs_como_rootfs=True),
                lambda d: d["desenho"]["decisoes"].update(
                    overlay_upper="f2fs"),
                lambda d: d["desenho"]["decisoes"].update(
                    mount_alegado=True),
                lambda d: d["desenho"]["decisoes"].update(
                    format_alegado=True),
                lambda d: d["desenho"]["decisoes"].update(writes_ufs=1),
                lambda d: d["desenho"]["decisoes"].update(writes_ufs=False),
        ):
            doc = copy.deepcopy(matriz())
            mut(doc)
            self.assertTrue(validar(doc))

    def test_bool_nao_e_int(self):
        for campo in ("authorizes", "flashable"):
            doc = copy.deepcopy(matriz())
            doc[campo] = 0
            self.assertTrue(validar(doc), campo)
        doc = copy.deepcopy(matriz())
        doc["hw_executado"] = False
        self.assertTrue(validar(doc))

    def test_motivo_evidencia_desbloqueio_compativeis(self):
        doc = copy.deepcopy(matriz())
        s = doc["desenho"]["slots"][0]
        s["motivo"] = "sem_hw73"  # incompativel com particao_alvo
        self.assertTrue(any("motivo" in e for e in validar(doc)))
        for nome, (m, e, d) in REGISTRO.items():
            self.assertTrue(m and e and d, nome)

    def test_arquivos_em_disco_conferem(self):
        for rel, conteudo in arquivos().items():
            atual = (LANE / rel).read_text(encoding="utf-8")
            self.assertEqual(atual, conteudo, rel)

    def test_cli_matriz_e_pass_rc0(self):
        self.assertEqual(_cli(LANE / "matriz.json").returncode, 0)
        for p in sorted((LANE / "fixtures").glob("pass-*.json")):
            self.assertEqual(_cli(p).returncode, 0, p.name)

    def test_cli_fail_rc1_e_token_rc2(self):
        for p in sorted((LANE / "fixtures").glob("fail-*.json")):
            esperado = 2 if "token" in p.name else 1
            self.assertEqual(_cli(p).returncode, esperado, p.name)

    def test_cli_uso_e_ilegivel_rc2(self):
        r = subprocess.run(
            [sys.executable, "-B", str(LANE / "f2fs14_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(_cli(LANE / "nao-existe.json").returncode, 2)

    def test_json_duplicado_e_constante_recusados(self):
        with self.assertRaises(ValueError):
            carregar('{"a": 1, "a": 2}')
        with self.assertRaises(ValueError):
            carregar('{"a": NaN}')

    def test_scan_lane_sem_pyc_sem_token_em_json(self):
        self.assertEqual(list(LANE.rglob("*.pyc")), [])
        self.assertEqual(list(LANE.rglob("__pycache__")), [])
        for p in list(LANE.rglob("*.json")):
            doc = json.loads(p.read_text(encoding="utf-8"))
            if "token" not in p.name:
                self.assertIsNone(token_perigoso(doc), p.name)

    def test_decisoes_registro_consistentes(self):
        self.assertEqual(set(matriz()["desenho"]["decisoes"]),
                         set(DECISOES))
        self.assertEqual(matriz()["desenho"]["resumo"], {
            "slots_total": len(SLOTS), "slots_nulos": len(SLOTS),
            "slots_preenchidos": 0, "decisoes_total": len(DECISOES)})

    def test_gen_check_rc0(self):
        r = subprocess.run(
            [sys.executable, "-B", str(LANE / "f2fs14_gen_fixtures.py"),
             "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
