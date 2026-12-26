"""Testes w9-73-erofs9 (offline, NAO-FLASHABLE, HW=0)."""
import copy
import glob
import importlib.util
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = os.path.join(ROOT, "lab/swarm/w9-73-erofs9")
spec = importlib.util.spec_from_file_location(
    "erofs9_checker", os.path.join(LANE, "erofs9_checker.py"))
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)
spec2 = importlib.util.spec_from_file_location(
    "erofs9_gen", os.path.join(LANE, "erofs9_gen_fixtures.py"))
gen = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(gen)


class TestErofs9(unittest.TestCase):
    def test_fixtures_veredito(self):
        arquivos = sorted(glob.glob(os.path.join(LANE, "fixtures/*.json")))
        self.assertGreaterEqual(len(arquivos), 16)
        neg = [a for a in arquivos if "/fail_" in a]
        self.assertGreaterEqual(len(neg), 12)
        for a in arquivos:
            with open(a, encoding="utf-8") as fh:
                rc, erros = chk.check(json.load(fh))
            if "/pass_" in a:
                self.assertEqual(rc, 0, (a, erros))
            else:
                self.assertNotEqual(rc, 0, a)

    def test_manifest_honesto_desconhecido(self):
        with open(os.path.join(LANE, "manifest.json"),
                  encoding="utf-8") as fh:
            m = json.load(fh)
        self.assertEqual(chk.check(m)[0], 0)
        self.assertEqual(m["estado"], "desconhecido")
        self.assertIs(m["authorizes"], False)
        self.assertEqual(m["hw_percent"], 0)

    def test_bool_nao_e_int(self):
        m = gen.base(); m["authorizes"] = 0
        self.assertNotEqual(chk.check(m)[0], 0)
        m = gen.base(); m["hw_percent"] = False
        self.assertNotEqual(chk.check(m)[0], 0)

    def test_rootfs_rw_reprova(self):
        m = gen.base(); m["rootfs"]["modo"] = "rw"
        self.assertNotEqual(chk.check(m)[0], 0)

    def test_overlay_em_ufs_reprova(self):
        for campo in ("upper", "work"):
            m = gen.base(); m["overlay"][campo] = "f2fs"
            self.assertNotEqual(chk.check(m)[0], 0, campo)

    def test_usr_boot_nunca_writable(self):
        for d in ("/usr", "/boot", "/"):
            m = gen.base()
            m["overlay"]["dirs_writable"] = ["/etc", "/var", d]
            self.assertNotEqual(chk.check(m)[0], 0, d)

    def test_sem_verity_reprova(self):
        m = gen.base(); m["integridade"]["fs_verity"] = False
        self.assertNotEqual(chk.check(m)[0], 0)

    def test_root_hash_casa_algo(self):
        m = gen.base(); m["integridade"]["hash_algo"] = "sha512"
        self.assertNotEqual(chk.check(m)[0], 0)
        m["integridade"]["root_hash"] = "b" * 128
        self.assertEqual(chk.check(m)[0], 0)

    def test_logging_e_permitir_reprovam(self):
        m = gen.base(); m["integridade"]["modo_verificacao"] = "logging"
        self.assertNotEqual(chk.check(m)[0], 0)
        m = gen.base(); m["integridade"]["em_falha"] = "permitir"
        self.assertNotEqual(chk.check(m)[0], 0)

    def test_zero_escrita_ufs(self):
        for k in ("trim", "discard", "journal_em_ufs", "swap_em_ufs",
                  "overlay_em_ufs", "pacman_direto_no_rootfs"):
            m = gen.base(); m["escrita_ufs"][k] = True
            self.assertNotEqual(chk.check(m)[0], 0, k)
        m = gen.base(); m["escrita_ufs"]["writes"] = True
        self.assertNotEqual(chk.check(m)[0], 0)

    def test_g4_sempre_blocked(self):
        m = gen.base(); m["gates"][4]["estado"] = "pass-offline"
        self.assertNotEqual(chk.check(m)[0], 0)

    def test_desconhecido_nao_afirma(self):
        m = gen.base("desconhecido"); m["integridade"] = gen.base()["integridade"]
        self.assertNotEqual(chk.check(m)[0], 0)

    def test_token_perigoso_rc2(self):
        m = gen.base(); m["rootfs"]["compressao"] = "mkfs.erofs"
        self.assertEqual(chk.check(m)[0], 2)

    def test_segredo_e_ip_reprovam(self):
        m = gen.base(); m["rootfs"]["private_key"] = "x"
        self.assertNotEqual(chk.check(m)[0], 0)
        m = gen.base(); m["device"] = "10.0.0.1"
        self.assertNotEqual(chk.check(m)[0], 0)

    def test_chave_extra_e_ausente(self):
        m = gen.base(); m["extra"] = 1
        self.assertNotEqual(chk.check(m)[0], 0)
        m = gen.base(); del m["overlay"]
        self.assertNotEqual(chk.check(m)[0], 0)
        self.assertNotEqual(chk.check(None)[0], 0)
        self.assertNotEqual(chk.check([])[0], 0)

    def test_cli_pass_e_ilegivel(self):
        ok = subprocess.run(
            [sys.executable, "-B", os.path.join(LANE, "erofs9_checker.py"),
             os.path.join(LANE, "manifest.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(
            [sys.executable, "-B", os.path.join(LANE, "erofs9_checker.py"),
             os.path.join(LANE, "nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)

    def test_gen_check(self):
        r = subprocess.run(
            [sys.executable, "-B",
             os.path.join(LANE, "erofs9_gen_fixtures.py"), "--check"],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_copia_profunda_nao_muta_base(self):
        m = copy.deepcopy(gen.base())
        self.assertEqual(chk.check(m)[0], 0)


if __name__ == "__main__":
    unittest.main()
