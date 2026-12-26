"""Testes w16-73-vfs16 (offline, NAO-FLASHABLE, HW=0, sem mount)."""
import copy
import glob
import importlib.util
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = os.path.join(ROOT, "lab/swarm/w16-73-vfs16")


def _load(nome, arquivo):
    spec = importlib.util.spec_from_file_location(
        nome, os.path.join(LANE, arquivo))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = _load("vfs16_checker", "vfs16_checker.py")
pol = _load("vfs16_policy", "vfs16_policy.py")


class TestVfs16(unittest.TestCase):
    def test_fixtures_veredito(self):
        arquivos = sorted(glob.glob(os.path.join(LANE, "fixtures/*.json")))
        self.assertGreaterEqual(len(arquivos), 13)
        neg = [a for a in arquivos if "/fail-" in a]
        self.assertGreaterEqual(len(neg), 12)
        for a in arquivos:
            with open(a, encoding="utf-8") as fh:
                erros = chk.validate(json.load(fh))
            if "/pass-" in a:
                self.assertEqual(erros, [], a)
            else:
                self.assertNotEqual(erros, [], a)

    def test_matriz_honesta_presenca_null_sem_mount(self):
        with open(os.path.join(LANE, "vfs16_matriz.json"),
                  encoding="utf-8") as fh:
            m = json.load(fh)
        self.assertEqual(chk.validate(m), [])
        self.assertIs(m["authorizes"], False)
        self.assertIs(m["flashable"], False)
        self.assertEqual(m["hw"], 0)
        self.assertEqual(m["placar"], {"feitos": 54, "total": 190})
        self.assertTrue(all(v is None for v in m["presenca"].values()))
        self.assertTrue(all(p["presenca"] is None
                            and p["montado_agora"] is False
                            for p in m["pontos"]))
        self.assertEqual(m["mount"]["quantidade_realizada"], 0)
        self.assertEqual(m["gates_cumpridos"], [])

    def test_bool_nao_e_int_e_float_reprova(self):
        for campo, valor in (("authorizes", 0), ("hw", False),
                             ("rc", False), ("hw", 0.0), ("hw", -1),
                             ("hw", 1)):
            m = pol.build_matriz()
            m[campo] = valor
            self.assertNotEqual(chk.validate(m), [], (campo, valor))

    def test_presenca_inventada_reprova(self):
        for k in pol.PRESENCA_KEYS:
            m = pol.build_matriz()
            m["presenca"][k] = True
            self.assertNotEqual(chk.validate(m), [], k)

    def test_pontos_ordem_tipo_flags_exatos(self):
        m = pol.build_matriz()
        m["pontos"] = m["pontos"][:-1]
        self.assertNotEqual(chk.validate(m), [])
        m = pol.build_matriz()
        m["pontos"][7]["flags_desenho"].remove("noexec")
        self.assertNotEqual(chk.validate(m), [])
        m = pol.build_matriz()
        m["pontos"][0]["flags_desenho"] = ["rw", "relatime"]
        self.assertNotEqual(chk.validate(m), [])

    def test_propagacao_private_obrigatoria(self):
        for i in range(len(pol.PONTOS)):
            m = pol.build_matriz()
            m["pontos"][i]["propagacao_desenho"] = "shared"
            self.assertNotEqual(chk.validate(m), [], i)

    def test_sem_mount_alegado(self):
        for k in pol.MOUNT_FALSE:
            m = pol.build_matriz()
            m["mount"][k] = True
            self.assertNotEqual(chk.validate(m), [], k)
        for k in pol.MOUNT_NULL:
            m = pol.build_matriz()
            m["mount"][k] = "inventado"
            self.assertNotEqual(chk.validate(m), [], k)
        m = pol.build_matriz()
        m["mount"]["quantidade_realizada"] = False
        self.assertNotEqual(chk.validate(m), [])

    def test_relacao_nao_duplica_nem_substitui(self):
        for k in ("duplica_erofs9", "duplica_overlayfs14",
                  "duplica_f2fs14", "duplica_namespaces15",
                  "vfs_eh_fs_concreto", "mount_eh_formatacao",
                  "mount_eh_persistencia", "vfs_substitui_fs_concreto"):
            m = pol.build_matriz()
            m["relacao"][k] = True
            self.assertNotEqual(chk.validate(m), [], k)

    def test_decisao_nunca_autorizada(self):
        for i in range(len(pol.DECISAO)):
            m = pol.build_matriz()
            m["decisao_desenho"][i]["autorizado_agora"] = True
            self.assertNotEqual(chk.validate(m), [], i)
            m = pol.build_matriz()
            m["decisao_desenho"][i]["exige_gates"] = False
            self.assertNotEqual(chk.validate(m), [], i)

    def test_resumo_recomputa(self):
        for k in ("pontos", "cenarios", "autorizados_agora",
                  "mounts_realizados", "pontos_montados"):
            m = pol.build_matriz()
            m["resumo"][k] += 1
            self.assertNotEqual(chk.validate(m), [], k)

    def test_gates_e_veredito_teto(self):
        m = pol.build_matriz()
        m["gates"][5]["estado"] = "cumprido"
        self.assertNotEqual(chk.validate(m), [])
        m = pol.build_matriz()
        m["veredito"] = "pronto-para-montar"
        self.assertNotEqual(chk.validate(m), [])

    def test_politica_fail_closed(self):
        for k, v in pol.POLITICA_BOOL.items():
            m = pol.build_matriz()
            m["politica"][k] = not v
            self.assertNotEqual(chk.validate(m), [], k)

    def test_contrabando_e_segredo_reprovam(self):
        m = pol.build_matriz()
        m["lacunas"].append("executar mount agora")
        self.assertNotEqual(chk.validate(m), [])
        m = pol.build_matriz()
        m["mount"]["private_key"] = "x"
        self.assertNotEqual(chk.validate(m), [])
        m = pol.build_matriz()
        m["dispositivo"] = ".".join(["10", "0", "0", "1"])
        self.assertNotEqual(chk.validate(m), [])

    def test_chave_extra_ausente_e_tipos(self):
        m = pol.build_matriz()
        m["extra"] = 1
        self.assertNotEqual(chk.validate(m), [])
        m = pol.build_matriz()
        del m["pontos"]
        self.assertNotEqual(chk.validate(m), [])
        self.assertNotEqual(chk.validate(None), [])
        self.assertNotEqual(chk.validate([]), [])
        self.assertNotEqual(chk.validate({}), [])

    def test_acoes_agora_e_proibidas(self):
        m = pol.build_matriz()
        m["acoes_agora"] = ["montar-agora"]
        self.assertNotEqual(chk.validate(m), [])
        m = pol.build_matriz()
        m["acoes_proibidas"] = m["acoes_proibidas"][:-1]
        self.assertNotEqual(chk.validate(m), [])

    def test_cli_pass_fail_e_ilegivel(self):
        ok = subprocess.run(
            [sys.executable, "-B", os.path.join(LANE, "vfs16_checker.py"),
             os.path.join(LANE, "vfs16_matriz.json"),
             os.path.join(LANE, "fixtures/pass-desenho.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        fail = subprocess.run(
            [sys.executable, "-B", os.path.join(LANE, "vfs16_checker.py"),
             os.path.join(LANE, "fixtures/fail-mount-realizado.json")],
            capture_output=True, text=True)
        self.assertEqual(fail.returncode, 1, fail.stdout + fail.stderr)
        bad = subprocess.run(
            [sys.executable, "-B", os.path.join(LANE, "vfs16_checker.py"),
             os.path.join(LANE, "nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)

    def test_gen_check(self):
        r = subprocess.run(
            [sys.executable, "-B", os.path.join(LANE, "vfs16_gen.py"),
             "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_copia_profunda_nao_muta_base(self):
        m = copy.deepcopy(pol.build_matriz())
        self.assertEqual(chk.validate(m), [])
        self.assertEqual(pol.build_matriz(), m)


if __name__ == "__main__":
    unittest.main()
