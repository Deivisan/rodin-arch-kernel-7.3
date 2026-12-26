import copy,json,pathlib,subprocess,sys,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
LANE=ROOT/"lab/swarm/w7-73-mailbox7"; FIX=LANE/"fixtures"
sys.path.insert(0,str(LANE))
from mailbox7_fsm import validate
def load(n): return json.loads((FIX/n).read_text())
class T(unittest.TestCase):
    def test_pass_fixtures(self):
        ps=sorted(FIX.glob("pass-*.json")); self.assertGreaterEqual(len(ps),3)
        for p in ps: self.assertEqual(validate(json.loads(p.read_text())),[],p.name)
    def test_fail_fixtures_ge12(self):
        fs=sorted(FIX.glob("fail-*.json")); self.assertGreaterEqual(len(fs),12)
        for p in fs: self.assertTrue(validate(json.loads(p.read_text())),p.name)
    def test_vazio_e_nao_objeto(self):
        for d in ({},[],None,"false",0,True): self.assertTrue(validate(d),repr(d))
    def test_bool_int_e_string(self):
        d=load("pass-minimo.json")
        for k,v in [("hw_evidence",False),("authorizes","false"),("flashable",0),("kernel",7.3)]:
            m=copy.deepcopy(d); m[k]=v; self.assertTrue(validate(m),(k,v))
    def test_ccif_unbound_invariante(self):
        d=load("pass-multi-restart-suspend-ccif-unbound.json")
        cc=[c for c in d["channels"] if c["kind"]=="modem-ccif"][0]
        self.assertIs(cc["bound"],False); self.assertEqual(cc["trace"],[])
        for bound,trace in [(True,[]),(False,[{"t_ms":0,"event":"probe","epoch":0,"seq":None}])]:
            m=copy.deepcopy(d); c=[x for x in m["channels"] if x["kind"]=="modem-ccif"][0]
            c["bound"],c["trace"]=bound,trace; self.assertTrue(validate(m))
    def test_restart_reseta_seq_mas_epoch_avanca(self):
        d=load("pass-multi-restart-suspend-ccif-unbound.json"); self.assertEqual(validate(d),[])
        m=copy.deepcopy(d); g=[c for c in m["channels"] if c["name"]=="gce-chan"][0]
        g["trace"][-1]["epoch"]=0; self.assertTrue(any("stale" in e or "epoch" in e for e in validate(m)))
    def test_retry_idempotente_limite(self):
        self.assertEqual(validate(load("pass-retry-drain.json")),[])
        self.assertTrue(validate(load("fail-retry-seq-diferente.json")))
        self.assertTrue(validate(load("fail-retry-excede.json")))
    def test_suspend_exige_drenado_e_resume_handshake(self):
        self.assertTrue(validate(load("fail-suspend-com-inflight.json")))
        self.assertTrue(validate(load("fail-resume-sem-handshake.json")))
    def test_ack_deadline_e_seq(self):
        for n in ("fail-ack-apos-deadline.json","fail-ack-seq-errado.json","fail-ack-sem-outstanding.json"):
            self.assertTrue(validate(load(n)),n)
    def test_tempo_estrito(self): self.assertTrue(validate(load("fail-tempo-nao-monotono.json")))
    def test_remove_terminal(self): self.assertTrue(validate(load("fail-evento-apos-remove.json")))
    def test_cli_rc(self):
        cli=str(LANE/"mailbox7_check.py")
        r=subprocess.run([sys.executable,cli,str(FIX/"pass-minimo.json")],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stdout)
        r=subprocess.run([sys.executable,cli,str(FIX/"fail-authorizes-true.json")],capture_output=True,text=True)
        self.assertEqual(r.returncode,1)
        r=subprocess.run([sys.executable,cli],capture_output=True,text=True); self.assertEqual(r.returncode,2)
        r=subprocess.run([sys.executable,cli,str(FIX/"nao-existe.json")],capture_output=True,text=True)
        self.assertNotEqual(r.returncode,0)
    def test_sem_ip_home_nos_artefatos(self):
        import re
        for p in list(LANE.rglob("*"))+[ROOT/"docs/swarm/w7-73-mailbox7.md",pathlib.Path(__file__)]:
            if p.is_file() and p.suffix in (".py",".md",".json",".sh"):
                s=p.read_text()
                self.assertIsNone(re.search(r"100\.\d+\.\d+\.\d+|"+"/ho"+"me/",s),str(p))
    def test_modulos_prefixados(self):
        pys=[p.name for p in LANE.glob("*.py")]
        self.assertTrue(pys and all(n.startswith("mailbox7_") for n in pys),pys)
if __name__=="__main__": unittest.main()
