import copy, json, pathlib, subprocess, sys, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
LAB=ROOT/"lab/swarm/w10-73-devfreq10"
sys.path.insert(0,str(LAB))
from devfreq10_checker import check
from devfreq10_modelo import decidir, matriz_esperada, DOMINIOS, EVIDENCIAS
from devfreq10_parsers import parse_frequencias, parse_governors, parse_threshold
SPEC=json.loads((LAB/"spec.json").read_text())
class Devfreq10(unittest.TestCase):
    def test_spec_passa(self): self.assertTrue(check(copy.deepcopy(SPEC)))
    def test_invariantes(self):
        self.assertEqual((SPEC["status"],SPEC["hw_validado_pct"],SPEC["authorizes"],SPEC["placar"]),("NAO-FLASHABLE",0,False,{"atual":54,"total":190}))
    def test_frequencias_null(self):
        for d in SPEC["dominios"]:
            for k in ("frequencias_hz","frequencia_min_hz","frequencia_max_hz","opp_tabela","tensao_uv","polling_ms","upthreshold_pct","downdifferential_pct","governor_selecionado","compatible","driver"):
                self.assertIsNone(d[k],k)
    def test_governor_nao_selecionado(self):
        self.assertIsNone(SPEC["governors"]["selecionado"]); self.assertFalse(SPEC["governors"]["provado_rodin"])
    def test_matriz_completa_bloqueada(self):
        self.assertEqual(SPEC["matriz"],matriz_esperada()); self.assertEqual(len(SPEC["matriz"]),6)
        self.assertTrue(all(c["veredito"].startswith("bloqueado-") for c in SPEC["matriz"]))
    def test_decidir_nunca_autoriza(self):
        for d in DOMINIOS:
            for e in EVIDENCIAS:
                r=decidir(d,e); self.assertFalse(r["authorizes"]); self.assertFalse(r["enable_liberado"]); self.assertIsNone(r["frequencias_hz"])
    def test_decidir_desconhecido(self):
        with self.assertRaises(ValueError): decidir("cpu","nenhuma")
        with self.assertRaises(ValueError): decidir("ddr-emi","hw")
    def test_parser_freq_sintetica(self): self.assertEqual(parse_frequencias("100 200 400"),[100,200,400])
    def test_parser_freq_negativos(self):
        for bad in ("","0","200 100","100 100","10.5","-5","abc","100,200"):
            with self.assertRaises(ValueError,msg=bad): parse_frequencias(bad)
    def test_parser_governors(self):
        self.assertEqual(parse_governors("passive simple_ondemand",SPEC["governors"]["conhecidos_genericos"]),["passive","simple_ondemand"])
        for bad in ("","inventado","passive passive"):
            with self.assertRaises(ValueError): parse_governors(bad,SPEC["governors"]["conhecidos_genericos"])
    def test_parser_threshold(self):
        self.assertEqual(parse_threshold("90"),90)
        for bad in ("","101","-1","9.5","true"):
            with self.assertRaises(ValueError): parse_threshold(bad)
    def test_fixtures_negativas_todas_falham(self):
        fx=sorted((LAB/"fixtures").glob("*.json")); self.assertGreaterEqual(len(fx),12)
        for f in fx:
            with self.assertRaises(Exception,msg=f.name): check(json.loads(f.read_text()))
    def test_mutacoes_tipo_estrito(self):
        for fn in (lambda d:d.update(authorizes=0),lambda d:d.update(authorizes="false"),lambda d:d.update(hw_validado_pct=False),lambda d:d.update(hw_validado_pct=-1),lambda d:d["placar"].update(total=191)):
            d=copy.deepcopy(SPEC); fn(d)
            with self.assertRaises(Exception): check(d)
    def test_run_sh(self):
        r=subprocess.run(["sh",str(LAB/"run.sh")],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stderr); self.assertIn("PASS",r.stdout)
    def test_doc_existe_e_marca(self):
        doc=(ROOT/"docs/swarm/w10-73-devfreq10.md").read_text()
        for s in ("NAO-FLASHABLE","HW=0","authorizes=false","54/190","frequencias"): self.assertIn(s,doc)
    def test_sem_contrabando_nos_owns(self):
        for p in list(LAB.rglob("*"))+[ROOT/"docs/swarm/w10-73-devfreq10.md",pathlib.Path(__file__)]:
            if p.is_file() and p.suffix in (".py",".md",".json",".sh"):
                t=p.read_text()
                self.assertNotRegex(t,r"100\.[0-9]+\.[0-9]+\.[0-9]+",str(p))
                # caminho home montado sem literal no proprio teste
                self.assertNotIn("/ho"+"me/",t,str(p))
if __name__=="__main__": unittest.main()
