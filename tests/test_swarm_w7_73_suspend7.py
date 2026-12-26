import copy, json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w7-73-suspend7"
sys.path.insert(0, str(LANE))
from suspend7_policy import (  # noqa: E402
    matriz, veredito, validar_limiares, classificar_bateria,
    proxima_classe_bateria, parse_logind_conf, parse_inibidores)
from suspend7_checker import check, TETO  # noqa: E402

LIM = {"critica_pct": 5, "baixa_pct": 15, "histerese_pct": 3,
       "aplicado": False, "medido": False}
PLANO = json.loads((LANE / "matriz.json").read_text())


class TestSuspend7(unittest.TestCase):
    def test_matriz_96_e_contagens(self):
        from collections import Counter
        c = Counter(x["veredito"] for x in matriz())
        self.assertEqual(sum(c.values()), 96)
        self.assertEqual(c["bloqueado-inibidor-block"], 48)
        self.assertEqual(c["adiado-inibidor-delay"], 24)
        self.assertEqual(c["desenho-s2idle-sem-autorizacao"], 6)

    def test_inibidor_mascara_emergencia(self):
        # Achado: block/delay vencem termica/critica na precedencia;
        # politica real precisaria override de emergencia (desenho).
        self.assertEqual(veredito("termica-alta", "block-logind", "s2idle-desenho")[0],
                         "bloqueado-inibidor-block")
        self.assertEqual(veredito("bateria-critica", "delay-logind", "s2idle-desenho")[0],
                         "adiado-inibidor-delay")

    def test_termica_e_critica_nao_suspendem(self):
        self.assertEqual(veredito("termica-alta", "nenhum", "deep-hipotetico")[0],
                         "bloqueado-termica-nao-suspende")
        self.assertEqual(veredito("bateria-critica", "nenhum", "s2idle-desenho")[0],
                         "bloqueado-critica-exige-desligar-desenho")

    def test_deep_disk_sem_inibidor(self):
        self.assertEqual(veredito("tampa-fechada", "nenhum", "deep-hipotetico")[0],
                         "bloqueado-sem-deep")
        self.assertEqual(veredito("tampa-fechada", "nenhum", "disk-hipotetico")[0],
                         "bloqueado-disk-sem-resume")

    def test_eixo_desconhecido(self):
        with self.assertRaises(ValueError):
            veredito("botao-x", "nenhum", "s2idle-desenho")

    def test_limiares_validos_e_invalidos(self):
        self.assertEqual(validar_limiares(LIM), [])
        for mut in ({"critica_pct": 15}, {"histerese_pct": 0},
                    {"baixa_pct": True}, {"baixa_pct": 15.0},
                    {"aplicado": True}, {"medido": "false"}):
            self.assertTrue(validar_limiares({**LIM, **mut}), mut)

    def test_classificar_fronteiras(self):
        self.assertEqual(classificar_bateria(5, LIM), "critica")
        self.assertEqual(classificar_bateria(6, LIM), "baixa")
        self.assertEqual(classificar_bateria(15, LIM), "baixa")
        self.assertEqual(classificar_bateria(16, LIM), "normal")
        for ruim in (-1, 101, True, "50"):
            with self.assertRaises(ValueError):
                classificar_bateria(ruim, LIM)

    def test_histerese_nao_oscila(self):
        self.assertEqual(proxima_classe_bateria("baixa", 18, LIM), "baixa")
        self.assertEqual(proxima_classe_bateria("baixa", 19, LIM), "normal")
        self.assertEqual(proxima_classe_bateria("critica", 8, LIM), "critica")
        self.assertEqual(proxima_classe_bateria("normal", 4, LIM), "critica")

    def test_parse_logind_vazio_e_valores(self):
        self.assertTrue(all(v is None for v in parse_logind_conf("").values()))
        got = parse_logind_conf("# c\n[Login]\nHandleLidSwitch=lock\n")
        self.assertEqual(got["HandleLidSwitch"], "lock")
        self.assertIsNone(got["IdleAction"])

    def test_parse_logind_erros(self):
        for txt in ("HandleLidSwitch=voar\n", "ChaveX=lock\n",
                    "HandleLidSwitch=lock\nHandleLidSwitch=ignore\n",
                    "HandleLidSwitch lock\n"):
            with self.assertRaises(ValueError, msg=txt):
                parse_logind_conf(txt)

    def test_parse_inibidores(self):
        self.assertEqual(parse_inibidores(""), [])
        self.assertEqual(parse_inibidores("a:b:delay\n")[0]["modo"], "delay")
        for txt in ("a:b:trava\n", "a:b\n", "a::block\n", "a:b:block\na:b:block\n"):
            with self.assertRaises(ValueError, msg=txt):
                parse_inibidores(txt)

    def test_plano_passa_e_teto(self):
        self.assertEqual(check(copy.deepcopy(PLANO)), [])
        r = subprocess.run([sys.executable, str(LANE / "suspend7_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn(TETO, r.stdout)

    def test_flags_estritas(self):
        for campo, valor in (("authorizes", True), ("authorizes", "false"),
                             ("executar", 0), ("flashable", None), ("hw", False)):
            p = copy.deepcopy(PLANO); p[campo] = valor
            self.assertTrue(check(p), (campo, valor))

    def test_fixtures_fail_todas_reprovam(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            self.assertTrue(check(json.loads(f.read_text())), f.name)
        passes = sorted((LANE / "fixtures").glob("pass-*.json"))
        self.assertEqual(len(passes), 1)
        self.assertEqual(check(json.loads(passes[0].read_text())), [])

    def test_sem_ip_nem_home_nos_owns(self):
        import re
        for f in list(LANE.rglob("*")) + [ROOT / "docs/swarm/w7-73-suspend7.md",
                                          Path(__file__)]:
            if f.is_file() and f.suffix in (".py", ".md", ".json", ".sh"):
                t = f.read_text(errors="ignore")
                self.assertNotIn("/ho" + "me/", t, str(f))
                self.assertIsNone(re.search(r"\b100\.\d+\.\d+\.\d+\b", t), str(f))


if __name__ == "__main__":
    unittest.main()
