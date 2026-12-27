import pathlib,shutil,subprocess,sys,tempfile,unittest
HERE=pathlib.Path(__file__).resolve().parent.parent
SRC=HERE.parents[2]/"arch/arm64/boot/dts/mediatek"
CHK=HERE/"check_regulator_rails.py"
def run(d): return subprocess.run([sys.executable,str(CHK),str(d)],capture_output=True,text=True,timeout=60)
class T(unittest.TestCase):
 def mut(self,fn,old,new):
  d=pathlib.Path(tempfile.mkdtemp()); shutil.copytree(SRC,d,dirs_exist_ok=True)
  p=d/fn; t=p.read_text(); assert old in t,old; p.write_text(t.replace(old,new,1)); return d
 def test_real_tree_passes_disabled(self):
  r=run(SRC); self.assertEqual(r.returncode,0,r.stdout+r.stderr)
  self.assertIn("PASS_DISABLED_COHERENT",r.stdout)
 def test_always_on_rejected(self):
  d=self.mut("mt6899.dtsi",'regulator-name = "mt6368_vusb";',
             'regulator-name = "mt6368_vusb"; regulator-always-on;')
  self.assertEqual(run(d).returncode,1)
 def test_flip_mt6368_rejected(self):
  d=self.mut("mt6899-rodin.dts",'&mt6368 {\n\tstatus = "disabled";',
             '&mt6368 {\n\tstatus = "okay";')
  self.assertEqual(run(d).returncode,1)
 def test_orphan_supply_rejected(self):
  d=self.mut("mt6899-rodin.dts",'&mt6368_vio28 {',
             '&uart0 { vio18-supply = <&mt6363_vio99>; };\n&mt6368_vio28 {')
  self.assertEqual(run(d).returncode,1)
 def test_board_constraint_out_of_range_rejected(self):
  d=self.mut("mt6899-rodin.dts","regulator-max-microvolt = <3000000>;",
             "regulator-max-microvolt = <3900000>;")
  self.assertEqual(run(d).returncode,1)
 def test_definition_okay_rejected(self):
  # Mutante fail-open: okay na definicao, sem override.
  d=pathlib.Path(tempfile.mkdtemp()); shutil.copytree(SRC,d,dirs_exist_ok=True)
  p=d/"mt6899.dtsi"; t=p.read_text(); i=t.index("mt6368: second-pmic@5")
  j=t.index('status = "disabled";',i)
  p.write_text(t[:j]+'status = "okay";'+t[j+len('status = "disabled";'):])
  self.assertEqual(run(d).returncode,1)
 def test_rail_removed_rejected(self):
  d=self.mut("mt6899.dtsi","mt6368_vtp: vtp {","mt6368_vtp_x: vtp {")
  self.assertEqual(run(d).returncode,1)
if __name__=="__main__": unittest.main()
