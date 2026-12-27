#!/usr/bin/env python3
"""Compila harness C contra o header real + roda checker. Offline."""
import pathlib, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
HARNESS = r'''
#include <stdio.h>
#include "rodin-touch-dual.h"
static int n, bad;
static void t(struct rodin_touch_gates g,int want_rc,int want_v,const char*s){
 enum rodin_touch_vendor v=99; int rc=rodin_touch_decide(&g,&v); n++;
 if(rc!=want_rc||(int)v!=want_v){bad++;printf("FAIL %s rc=%d v=%d\n",s,rc,v);}
 else printf("PASS %s\n",s);}
int main(void){
 struct rodin_touch_gates ok={1,1,1,0,1,1,0};
 t(ok,0,1,"goodix-unico");
 ok.goodix_id_match=0; ok.focaltech_id_match=1; t(ok,0,2,"focal-unico");
 ok.goodix_id_match=1; t(ok,-EIO,0,"ambos-match-recusa");
 ok.goodix_id_match=0; ok.focaltech_id_match=0; t(ok,-ENODEV,0,"nenhum-match");
 ok.focaltech_id_match=1; ok.dt_enabled=0; t(ok,-ENODEV,0,"dt-disabled");
 ok.dt_enabled=1; ok.providers_ready=0; t(ok,-EPROBE_DEFER,0,"sem-provider");
 ok.providers_ready=1; ok.storm_guard_armed=0; t(ok,-EPROBE_DEFER,0,"sem-storm-guard");
 ok.storm_guard_armed=1; ok.storm_latched=1; t(ok,-EIO,0,"storm-latched");
 ok.storm_latched=0; ok.protocol_ported=0; t(ok,-ENODEV,0,"protocolo-nao-portado");
 enum rodin_touch_vendor v; n++; if(rodin_touch_decide(0,&v)!=-EINVAL){bad++;printf("FAIL null\n");} else printf("PASS null\n");
 printf("C-HARNESS %d/%d\n",n-bad,n); return bad?1:0;}
'''
class T(unittest.TestCase):
    def test_checker(self):
        r=subprocess.run(["python3",str(ROOT/"scripts/check-rodin-touch-dual.py")],
                         capture_output=True,text=True)
        print(r.stdout); self.assertEqual(r.returncode,0,r.stdout+r.stderr)
    def test_c_arbitration(self):
        inc=str(ROOT/"drivers/input/touchscreen")
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d); (p/"h.c").write_text(HARNESS)
            r=subprocess.run(["cc","-std=c11","-Wall","-Wextra","-Werror",
                              "-I",inc,str(p/"h.c"),"-o",str(p/"h")],
                             capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            r=subprocess.run([str(p/"h")],capture_output=True,text=True)
            print(r.stdout); self.assertEqual(r.returncode,0)
            self.assertIn("C-HARNESS 10/10",r.stdout)
if __name__=="__main__": unittest.main(verbosity=2)
