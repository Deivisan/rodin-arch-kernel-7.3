#!/usr/bin/env python3
"""Compila harness C contra o header real + roda checker. Offline."""
import importlib.util, pathlib, shutil, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "touch_dual", ROOT/"scripts/check-rodin-touch-dual.py")
touch_dual = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(touch_dual)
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
 /* lane5: lista compatible inventada/duplicada e forma SPI */
 struct {enum rodin_touch_vendor cl; const char *first; int cnt; int want; const char *s;} cc[]={
  {RODIN_TOUCH_GOODIX_GT9916R,"goodix,gt9916r",1,0,"compat-goodix-exata"},
  {RODIN_TOUCH_FOCALTECH_FT3683G,"focaltech,ft3683g",1,0,"compat-focal-exata"},
  {RODIN_TOUCH_FOCALTECH_FT3683G,"focaltech,ft3683g",2,-EINVAL,"compat-extra-inventada"},
  {RODIN_TOUCH_GOODIX_GT9916R,"goodix,gt9916r",2,-EINVAL,"compat-duplicada"},
  {RODIN_TOUCH_GOODIX_GT9916R,"xiaomi,touch-spi",1,-EINVAL,"compat-shared-sozinha"},
  {RODIN_TOUCH_GOODIX_GT9916R,"focaltech,ft3683g",1,-EINVAL,"compat-outro-vendor"},
  {RODIN_TOUCH_GOODIX_GT9916R,0,0,-EINVAL,"compat-ausente"},
  {RODIN_TOUCH_NONE,"goodix,gt9916r",1,-EINVAL,"compat-claim-invalido"}};
 for(unsigned i=0;i<sizeof(cc)/sizeof(cc[0]);i++){n++;
  if(rodin_touch_compatible_exact(cc[i].cl,cc[i].first,cc[i].cnt)!=cc[i].want)
   {bad++;printf("FAIL %s\n",cc[i].s);} else printf("PASS %s\n",cc[i].s);}
 struct {unsigned cs,mode,hz; int want; const char *s;} ss[]={
  {0,0,15000000,1,"spi-forma-pin"},{1,0,15000000,0,"spi-cs1-inventado"},
  {0,1,15000000,0,"spi-cpha-inventado"},{0,0,14000000,0,"spi-14mhz-drift"},
  {0,0,0,0,"spi-sem-frequencia"},{0,0,16000000,0,"spi-acima-pin"}};
 for(unsigned i=0;i<sizeof(ss)/sizeof(ss[0]);i++){n++;
  if((int)rodin_touch_spi_shape_exact(ss[i].cs,ss[i].mode,ss[i].hz,15000000)!=ss[i].want)
   {bad++;printf("FAIL %s\n",ss[i].s);} else printf("PASS %s\n",ss[i].s);}
 printf("C-HARNESS %d/%d\n",n-bad,n); return bad?1:0;}
'''
# Arquivos que o checker le; mutante roda numa copia minima deles.
CHECKER_FILES = (
    "scripts/check-rodin-touch-dual.py",
    "arch/arm64/boot/dts/mediatek/mt6899-touch-goodix.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-touch-focaltech.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
    "drivers/input/touchscreen/rodin-touch-dual.h",
    "drivers/input/touchscreen/goodix-gt9916r.c",
    "drivers/input/touchscreen/focaltech-ft3683g.c",
    "arch/arm64/configs/rodin-73-touch-dual.config",
)
class T(unittest.TestCase):
    def test_checker(self):
        r=subprocess.run(["python3",str(ROOT/"scripts/check-rodin-touch-dual.py")],
                         capture_output=True,text=True)
        print(r.stdout); self.assertEqual(r.returncode,0,r.stdout+r.stderr)
    def _run_mutant(self, rel, anchor, inject):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            for f in CHECKER_FILES:
                dst=root/f; dst.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(ROOT/f,dst)
            p=root/rel; txt=p.read_text()
            self.assertIn(anchor,txt)
            p.write_text(txt.replace(anchor,anchor+inject,1))
            return subprocess.run(
                ["python3",str(root/"scripts/check-rodin-touch-dual.py")],
                capture_output=True,text=True)
    def test_provider_armado_falha(self):
        # IRQ declarada no fragmento main: provider inexistente +
        # storm GPIO9; tem que falhar mesmo com status disabled.
        r=self._run_mutant(CHECKER_FILES[1],'\t\tstatus = "disabled";',
            '\n\t\tinterrupt-parent = <&pio>;\n\t\tinterrupts = <9 0x2008>;')
        print(r.stdout); self.assertEqual(r.returncode,1,r.stdout)
        self.assertIn("FAIL goodix sem provider armado",r.stdout)
    def test_gpio_supply_vendor_falha(self):
        r=self._run_mutant(CHECKER_FILES[2],'\tstatus = "disabled";',
            '\n\tfocaltech,irq-gpio = <&pio 9 0x2008>;'
            '\n\tiovdd_focal-supply = <&mt6368_vtp>;')
        print(r.stdout); self.assertEqual(r.returncode,1,r.stdout)
        self.assertIn("FAIL focaltech sem provider armado",r.stdout)
    def test_pinctrl_no_override_rodin_falha(self):
        r=self._run_mutant(CHECKER_FILES[3],'&goodix_touch {',
            '\n\tpinctrl-names = "default";\n\tpinctrl-0 = <&ts_int>;')
        print(r.stdout); self.assertEqual(r.returncode,1,r.stdout)
        self.assertIn("FAIL rodin &goodix_touch",r.stdout)
    def test_mencao_em_comentario_passa(self):
        r=self._run_mutant(CHECKER_FILES[1],'&spi1 {',
            '\n\t/* interrupts = <9 0x2008>; so comentario */')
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
            self.assertIn("C-HARNESS 24/24",r.stdout)

class Negativos(unittest.TestCase):
    """Mutantes noite-0400 lane03: escapavam do checker substring."""
    @classmethod
    def setUpClass(cls):
        dts = ROOT/"arch/arm64/boot/dts/mediatek"
        cls.g = (dts/"mt6899-touch-goodix.dtsi").read_text()
        cls.f = (dts/"mt6899-touch-focaltech.dtsi").read_text()
        cls.h = (ROOT/"drivers/input/touchscreen/rodin-touch-dual.h").read_text()
        cls.c = (ROOT/"arch/arm64/configs/rodin-73-touch-dual.config").read_text()
        cls.drv = ((ROOT/"drivers/input/touchscreen/goodix-gt9916r.c").read_text()
                   + (ROOT/"drivers/input/touchscreen/focaltech-ft3683g.c").read_text())
    def check(self, g=None, f=None, h=None, c=None, drv=None):
        return touch_dual.check_texts(g or self.g, f or self.f,
                                      h or self.h, c or self.c,
                                      self.drv if drv is None else drv)
    def test_probe_sem_guarda_compatible_fails(self):
        # Um vendor sem a guarda de lista = forma inventada passa.
        drv = self.drv.replace("rodin_touch_compatible_exact(",
                               "rodin_touch_claim_check(", 1)
        self.assertTrue(self.check(drv=drv))
    def test_probe_com_api_hw_fails(self):
        self.assertTrue(self.check(
            drv=self.drv + "\nint x(void){return spi_write(0,0,0);}\n"))
    def test_probe_teto_solto_fails(self):
        self.assertTrue(self.check(
            drv=self.drv + "\nint y; int z = y > 0 ? spi->max_speed_hz > 1 : 0;\n"))
    def test_pristine_passes(self):
        self.assertEqual(self.check(), [])
    def test_flip_ok_alias_com_padding_fails(self):
        pad = '\n/* status = "disabled" status = "disabled" status = "disabled" */\n'
        g = self.g.replace('status = "disabled";', 'status="ok";') + pad
        f = self.f.replace('status = "disabled";', 'status="ok";')
        self.assertTrue(self.check(g=g, f=f))
    def test_flip_okay_fails(self):
        f = self.f.replace('status = "disabled";', 'status = "okay";')
        self.assertTrue(self.check(f=f))
    def test_delete_property_status_fails(self):
        pad = '\n/* status = "disabled" status = "disabled" status = "disabled" */\n'
        f = self.f.replace('status = "disabled";',
                           '/delete-property/ status;') + pad
        self.assertTrue(self.check(f=f))
    def test_driver_m_so_em_comentario_fails(self):
        c = self.c.replace("CONFIG_TOUCHSCREEN_GOODIX_BERLIN_SPI=m",
                           "# CONFIG_TOUCHSCREEN_GOODIX_BERLIN_SPI=m")
        self.assertTrue(self.check(c=c))
    def test_driver_y_fails(self):
        c = self.c.replace("CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m",
                           "CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=y")
        self.assertTrue(self.check(c=c))
    def test_arbitragem_so_em_comentario_fails(self):
        h = ("/* NAO-FLASHABLE goodix_id_match && g->focaltech_id_match "
             "storm_latched !g->dt_enabled -EPROBE_DEFER RODIN_TOUCH_NONE */\n")
        self.assertTrue(self.check(h=h))
    def test_include_focaltech_ausente_fails(self):
        # Lane8: fragmento no disco sem #include no board = orfao,
        # focaltech,* fora do DTB com checker verde.
        r = ('#include "mt6899-i2c-spi.dtsi"\n'
             '#include "mt6899-touch-goodix.dtsi"\n')
        self.assertTrue(touch_dual.include_fails(r))
        self.assertTrue(touch_dual.include_fails(
            r + '/* #include "mt6899-touch-focaltech.dtsi" */\n'))
    def test_include_touch_ordem_e_duplicado_fails(self):
        ok = ('#include "mt6899-i2c-spi.dtsi"\n'
              '#include "mt6899-touch-goodix.dtsi"\n'
              '#include "mt6899-touch-focaltech.dtsi"\n')
        self.assertEqual(touch_dual.include_fails(ok), [])
        invertido = ('#include "mt6899-i2c-spi.dtsi"\n'
                     '#include "mt6899-touch-focaltech.dtsi"\n'
                     '#include "mt6899-touch-goodix.dtsi"\n')
        self.assertTrue(touch_dual.include_fails(invertido))
        self.assertTrue(touch_dual.include_fails(
            ok + '#include "mt6899-touch-focaltech.dtsi"\n'))
if __name__=="__main__": unittest.main(verbosity=2)
