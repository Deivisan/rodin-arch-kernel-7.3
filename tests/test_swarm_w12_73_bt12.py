import copy,json,subprocess,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; LANE=ROOT/"lab/swarm/w12-73-bt12"
sys.path.insert(0,str(LANE))
from bt12_checker import check
from bt12_gen_fixtures import example,fixtures
class Bt12(unittest.TestCase):
    def test_example_defer_teto(self):
        v,r=check(example()); self.assertEqual(v,"DEFER"); self.assertIn("placeholder",r[0])
    def test_fixtures_e_negativas(self):
        fx=json.loads((LANE/"fixtures.json").read_text())
        self.assertGreaterEqual(sum(x["expected"]=="BLOCK" for x in fx),12)
        for x in fx:
            ev=json.loads(json.dumps(x["evidence"]).replace("__LEAK_ADDR__",":".join(["AA"]*6)).replace("__LEAK_PATH__","/ho"+"me/x"))
            self.assertEqual(check(ev)[0],x["expected"],x["id"])
    def test_gerador_deterministico(self):
        before={p.name:p.read_bytes() for p in LANE.glob("*.json")}
        subprocess.run([sys.executable,str(LANE/"bt12_gen_fixtures.py")],check=True,capture_output=True)
        self.assertEqual(before,{p.name:p.read_bytes() for p in LANE.glob("*.json")})
    def test_pass_inalcancavel(self):
        for x in fixtures(): self.assertNotEqual(check(x["evidence"])[0],"PASS")
    def test_claims_block(self):
        for k in example()["hci_design"]["claims"]:
            e=example(); e["hci_design"]["claims"][k]=True; self.assertEqual(check(e)[0],"BLOCK",k)
    def test_placeholder_travado(self):
        for k,v in [("bd_addr_state","provisioned_redacted"),("bd_addr_real_present",True),("unique",True),("persisted",True),("provisioning_pending",False)]:
            e=example(); e["identity"][k]=v; self.assertEqual(check(e)[0],"BLOCK",k)
    def test_transporte(self):
        for t in ("chrdev_beif_no_hci","hci_uart","desconhecido"):
            e=example(); e["hci_design"]["transport"]=t; self.assertEqual(check(e)[0],"BLOCK",t)
    def test_framing_filas_limites(self):
        for path,v in [(("framing","acl_channel"),False),(("queues","max_acl_queue"),0),(("queues","max_acl_queue"),1025),(("queues","max_command_queue"),True)]:
            e=example(); e["hci_design"][path[0]][path[1]]=v; self.assertEqual(check(e)[0],"BLOCK")
        e=example(); e["hci_design"]["queues"]["max_acl_queue"]=1024; self.assertEqual(check(e)[0],"DEFER")
    def test_reset_ordenado(self):
        e=example(); e["hci_design"]["lifecycle"]["reset_sequence"].reverse(); self.assertEqual(check(e)[0],"BLOCK")
        e=example(); e["hci_design"]["lifecycle"]["reset_sequence"].pop(); self.assertEqual(check(e)[0],"BLOCK")
    def test_timeout_retry_fronteiras(self):
        for k,v,exp in [("timeout_ms",100,"DEFER"),("timeout_ms",99,"BLOCK"),("max_retries",3,"DEFER"),("max_retries",4,"BLOCK")]:
            e=example(); e["hci_design"]["lifecycle"][k]=v; self.assertEqual(check(e)[0],exp,(k,v))
    def test_tipos_estritos(self):
        for k,v in [("authorizes","false"),("flashable",0),("placar_hw_pct",False),("hw_validated",0)]:
            e=example(); e[k]=v; self.assertEqual(check(e)[0],"BLOCK",k)
    def test_acoes_e_hw0(self):
        for k in example()["actions"]:
            e=example(); e["actions"][k]=True; self.assertEqual(check(e)[0],"BLOCK",k)
    def test_proveniencia_fronteira(self):
        e=example(); e["provenance"]["age_s"]=86400; self.assertEqual(check(e)[0],"DEFER")
        e["provenance"]["age_s"]=86401; self.assertEqual(check(e)[0],"BLOCK")
    def test_vazamento_dinamico(self):
        e=example(); e["identity"]["bd_addr_token"]=":".join(["BB"]*6); self.assertEqual(check(e)[0],"BLOCK")
        e=example(); e["extra_irk"]="x"; self.assertEqual(check(e)[0],"BLOCK")
    def test_matriz(self):
        m=json.loads((LANE/"matriz.json").read_text())
        self.assertFalse(m["pass_reachable"]); self.assertFalse(m["authorizes"]); self.assertEqual(m["placar_hw_pct"],0)
    def test_cli(self):
        p=subprocess.run([sys.executable,str(LANE/"bt12_checker.py"),str(LANE/"evidence.example.json")],capture_output=True,text=True)
        self.assertEqual(p.returncode,3); self.assertIn("NAO-FLASHABLE",p.stdout)
        p=subprocess.run([sys.executable,str(LANE/"bt12_checker.py"),"--fixtures"],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stdout)
        p=subprocess.run([sys.executable,str(LANE/"bt12_checker.py"),"/nonexistent"],capture_output=True,text=True)
        self.assertEqual(p.returncode,2)
if __name__=="__main__": unittest.main()
