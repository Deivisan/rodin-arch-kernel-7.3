#!/usr/bin/env python3
"""Testes do gate EMI bus-protection (registry 62/62 + syscons).

Rodar da raiz do repo (ou do staging path-final):
  python3 -B -m unittest tests.test_check_rodin_emi_busprot -v

Negativos centrais: 62 steps sinteticos sem prova vendor NAO abrem
o gate (o checker antigo aceitava); step sem tupla no manifest,
duplicado, >7/dominio, regmap/dominio/ctrl errados, offset
desalinhado, mask zero, vendor_ref invalido, regmap so como string,
BUS_PROT direto e flip de status sem bp provado falham todos.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# No staging, os arquivos nao alterados vem da lane 22 (wt real);
# no repo integrado, vem da propria arvore.
FALLBACK = ROOT.parents[1] / "22-ci-fix" / "wt"
CHECKER = ROOT / "scripts/check-rodin-emi-busprot.py"
FILES = [
    "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi",
    "drivers/pmdomain/mediatek/mt6899-pm-domains.h",
    "drivers/pmdomain/mediatek/mt6899-bp-steps.h",
    "include/dt-bindings/power/mediatek,mt6899-power.h",
    "scripts/mt6899-bp-vendor-manifest.json",
]
SCPSYS, HEADER, REGISTRY, POWER, MANIFEST = FILES
PATCH = ROOT.parent / "mt6899-pm-domains.patch"

SPM_DOMAINS = ["MD", "CONN", "PERI_USB0", "PERI_AUDIO", "ADSP_AO",
               "ADSP_INFRA", "ADSP_TOP_DORMANT"]
HFRP_DOMAINS = ["MM_INFRA", "ISP_VCORE", "ISP_MAIN", "ISP_TRAW",
                "ISP_DIP1", "VDE0", "VDE1", "VEN0", "VEN1",
                "CAM_VCORE", "CAM_MAIN", "CAM_MRAW", "CAM_SUBA",
                "CAM_SUBB", "CAM_SUBC", "CAM_CCU", "CAM_CCU_AO",
                "DISP_VCORE", "DIS1_SHUTDOWN", "MML0_SHUTDOWN",
                "MML1_SHUTDOWN", "DIS0_SHUTDOWN", "OVL0_SHUTDOWN",
                "DP_TX", "CSI_RX"]
REGMAP_ENUMS = ["MT6899_BP_REGMAP_INFRA_IFRBUS_AO",
                "MT6899_BP_REGMAP_EMI_NEMICFG_AO",
                "MT6899_BP_REGMAP_EMI_SEMICFG_AO",
                "MT6899_BP_REGMAP_VLPCFG"]
REGMAP_NAMES = ["infra-ifrbus-ao", "emi-nemicfg-ao",
                "emi-semicfg-ao", "vlpcfg"]


VENDOR_SHA256 = ("596fc7df16012a35a58ccfb9c2d0fdd9ae290ba01db782f918"
                 "d5aafc820b5a66")
# 21 dominios com bp_table vendor (11 HWV/mm-infra ficam fora)
BP_DOMAINS = ([("SPM", d) for d in SPM_DOMAINS] +
              [("HFRP", d) for d in (
                  "ISP_MAIN", "ISP_TRAW", "ISP_DIP1", "CAM_MAIN",
                  "CAM_MRAW", "CAM_SUBA", "CAM_SUBB", "CAM_SUBC",
                  "CAM_CCU", "DISP_VCORE", "MML0_SHUTDOWN",
                  "MML1_SHUTDOWN", "DIS0_SHUTDOWN", "OVL0_SHUTDOWN")])


def synthetic_steps(n=62):
    """Steps na distribuicao vendor exata: IFR45 EMI-nemi1 (md)
    EMI-semi1 (md) VLP15; offsets na janela 0x1000, refs <= 822."""
    steps = []
    # os 2 steps EMI reais do md (vendor linhas 204/206)
    for ri, ref in ((1, 204), (2, 206)):
        steps.append({
            "ctrl": "SPM", "domain": "MT6899_POWER_DOMAIN_MD",
            "regmap": REGMAP_NAMES[ri], "set": 0x84, "clr": 0x88,
            "sta": 0x8c, "mask": 0xc0, "ignore_clr_ack": False,
            "vendor_ref": f"mtk-scpsys-mt6899.c:{ref}",
            "_enum": REGMAP_ENUMS[ri]})
    for i in range(60):
        ctrl, dom = BP_DOMAINS[i % len(BP_DOMAINS)]
        ri = 0 if i < 45 else 3  # 45 infra + 15 vlpcfg
        steps.append({
            "ctrl": ctrl,
            "domain": f"MT6899_POWER_DOMAIN_{dom}",
            "regmap": REGMAP_NAMES[ri],
            "set": 0x10 + 4 * i, "clr": 0x210 + 4 * i,
            "sta": 0x410 + 4 * i, "mask": 1 << (i % 16),
            "ignore_clr_ack": i != 0,  # i=0: md IFR espera ack
            # refs crescentes apos EMI 204/206 (ordem bp_table)
            "vendor_ref": f"mtk-scpsys-mt6899.c:{210 + i}",
            "_enum": REGMAP_ENUMS[ri],
        })
    return steps[:n]


def step_line(s):
    return (f"\tMT6899_BP_STEP(MT6899_BP_CTRL_{s['ctrl']}, "
            f"{s['domain']}, {s['_enum']}, {s['set']:#x}, "
            f"{s['clr']:#x}, {s['sta']:#x}, {s['mask']:#x}, "
            f"{'true' if s['ignore_clr_ack'] else 'false'}, "
            f"\"{s['vendor_ref']}\"),")


class EmiBusprotGate(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="emi-busprot-"))
        for rel in FILES:
            src = ROOT / rel
            if not src.is_file():
                src = FALLBACK / rel
            self.assertTrue(src.is_file(), f"fixture missing: {rel}")
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        # header do staging recebe o patch da lane (include registry)
        hdr = self.tmp / HEADER
        if "mt6899-bp-steps.h" not in hdr.read_text():
            self.assertTrue(PATCH.is_file(), "patch da lane ausente")
            r = subprocess.run(["patch", "-p1", "-d", str(self.tmp),
                                "-i", str(PATCH)],
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # mt6899.dtsi minimo p/ teste de override (checker varre glob)
        (self.tmp / "arch/arm64/boot/dts/mediatek/mt6899.dtsi").write_text(
            "/* fixture lane37 */\n")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_checker(self):
        r = subprocess.run(
            [sys.executable, "-B", str(CHECKER), "--root", str(self.tmp)],
            capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def mutate(self, rel, old, new, count=1):
        p = self.tmp / rel
        t = p.read_text()
        self.assertIn(old, t, f"anchor missing in {rel}: {old!r}")
        p.write_text(t.replace(old, new, count))

    def install_steps(self, steps, manifest_steps=None, extracted=True,
                      sha=VENDOR_SHA256, ported=None):
        lines = "\n".join(step_line(s) for s in steps)
        p = self.tmp / REGISTRY
        t2, n = re.subn(
            r"static const struct mt6899_bp_step mt6899_bp_steps\[\]"
            r" __maybe_unused = \{.*?\n\};",
            "static const struct mt6899_bp_step "
            "mt6899_bp_steps[] __maybe_unused = {\n" + lines + "\n};",
            p.read_text(), flags=re.S)
        self.assertEqual(n, 1)
        p.write_text(t2)
        self.mutate(HEADER, "#define MT6899_BP_PORTED_STEPS\t\t62",
                    f"#define MT6899_BP_PORTED_STEPS\t\t"
                    f"{len(steps) if ported is None else ported}")
        man = json.loads((self.tmp / MANIFEST).read_text())
        src = steps if manifest_steps is None else manifest_steps
        man["steps"] = [{k: v for k, v in s.items() if k != "_enum"}
                        for s in src]
        man["vendor"]["extracted"] = extracted
        man["vendor"]["sha256"] = sha
        (self.tmp / MANIFEST).write_text(json.dumps(man))

    def enable_flip(self):
        self.mutate(HEADER, "#define MT6899_SCPSYS_ENABLE_ALLOWED\t0",
                    "#define MT6899_SCPSYS_ENABLE_ALLOWED\t1")
        p = self.tmp / SCPSYS
        head, sep, tail = p.read_text().partition("\nscpsys:")
        # syscons (head) e controladores (tail) okay; o
        # mediatek,bus-prot (4 phandles, ordem vendor) ja esta
        # nos dois controladores na base -- nao duplicar a prop.
        head = head.replace('status = "disabled";', 'status = "okay";')
        tail = tail.replace('status = "disabled";',
                            'status = "okay";')
        p.write_text(head + sep + tail)

    # --- positivo real: 62/62 provado, disabled, ENABLE=0 ---
    def test_real_tree_passes_disabled_incomplete(self):
        rc, out = self.run_checker()
        self.assertEqual(rc, 0, out)
        self.assertIn("total=32", out)
        self.assertIn("counted=62/62", out)
        self.assertIn("domains_covered=21/32", out)
        self.assertIn("proven_complete=True", out)
        self.assertIn("enable_allowed=0", out)
        self.assertIn("syscons disabled, flips=[]", out)

    def test_complete_proven_bp_allows_flip(self):
        # So prova que o gate nao e um "nunca": 62 steps estruturados
        # + manifest extraido com sha pinado + 4 phandles + allowed.
        self.install_steps(synthetic_steps())
        self.enable_flip()
        rc, out = self.run_checker()
        self.assertEqual(rc, 0, out)
        self.assertIn("proven_complete=True", out)
        self.assertIn("domains_covered=21/32", out)

    # --- o furo antigo: 62 inventados sem prova ---
    def test_62_synthetic_steps_without_manifest_proof_fail(self):
        self.install_steps(synthetic_steps(), manifest_steps=[],
                           extracted=False, sha=None)
        self.enable_flip()
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("without manifest proof", out)

    def test_62_steps_extracted_without_sha_fail(self):
        self.install_steps(synthetic_steps(), extracted=True, sha=None)
        self.enable_flip()
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("without pinned vendor", out)

    def test_one_step_missing_from_manifest_fails(self):
        steps = synthetic_steps()
        self.install_steps(steps, manifest_steps=steps[:-1])
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("registry/manifest mismatch", out)

    def test_old_unstructured_step_form_fails(self):
        # forma antiga aceita pelo checker pre-lane37
        lines = "\n".join(f"MT6899_BP_STEP({i % 32}, infra, {i * 4:#x});"
                          for i in range(62))
        p = self.tmp / REGISTRY
        t2, n = re.subn(
            r"static const struct mt6899_bp_step mt6899_bp_steps\[\]"
            r" __maybe_unused = \{.*?\n\};",
            lines + "\nstatic const struct mt6899_bp_step "
            "mt6899_bp_steps[] __maybe_unused = {\n};",
            p.read_text(), flags=re.S)
        self.assertEqual(n, 1)
        p.write_text(t2)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("not in structured 9-arg form", out)

    # --- steps malformados ---
    def test_duplicate_step_fails(self):
        s = synthetic_steps(1)
        self.install_steps(s + s)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("duplicate step", out)

    def test_more_than_7_steps_per_domain_fails(self):
        steps = synthetic_steps(8)
        for s in steps:
            s["ctrl"], s["domain"] = "SPM", "MT6899_POWER_DOMAIN_MD"
        self.install_steps(steps)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("SPM_MAX_BUS_PROT_DATA", out)

    def test_domain_of_wrong_ctrl_fails(self):
        steps = synthetic_steps(1)
        steps[0]["ctrl"] = "HFRP"  # MD e SPM
        self.install_steps(steps)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("is SPM, not HFRP", out)

    def test_unknown_regmap_fails(self):
        steps = synthetic_steps(1)
        steps[0]["_enum"] = "MT6899_BP_REGMAP_EMI_INVENTADO"
        self.install_steps(steps)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("unknown regmap", out)

    def test_unaligned_offset_and_zero_mask_fail(self):
        steps = synthetic_steps(1)
        steps[0]["set"] = 0x102
        steps[0]["mask"] = 0
        self.install_steps(steps)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("not 4-aligned", out)
        self.assertIn("mask 0x0 zero", out)

    def test_bad_vendor_ref_fails(self):
        steps = synthetic_steps(1)
        steps[0]["vendor_ref"] = "chute.c:1"
        self.install_steps(steps)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("vendor_ref", out)

    # --- bypass / regmap / flip (herdados, endurecidos) ---
    def test_direct_bus_prot_bypass_fails(self):
        self.mutate(HEADER, "\t.name = \"md\",",
                    "\t.name = \"md\",\n\t.bp_cfg = { "
                    "BUS_PROT_WR(INFRA, BIT(0), 0x0, 0x4, 0x8) },")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("bypass", out)

    def test_regmap_names_as_strings_only_fail(self):
        p = self.tmp / SCPSYS
        head, sep, tail = p.read_text().partition("\nscpsys:")
        p.write_text(head + sep + tail.replace(
            'status = "disabled";',
            'bus-prot-names = "infra-ifrbus-ao", "emi-nemicfg-ao", '
            '"emi-semicfg-ao", "vlpcfg";\n\tstatus = "disabled";', 1))
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("string/comment is not a phandle", out)

    def test_partial_regmap_phandles_fail(self):
        # base ja tem os 4 phandles: parcial = truncar a prop
        # existente do scpsys (1a ocorrencia), nao acrescentar outra
        self.mutate(SCPSYS,
                    "mediatek,bus-prot = <&infra_ifrbus_ao>, "
                    "<&emi_nemicfg_ao>,\n\t\t\t    "
                    "<&emi_semicfg_ao>, <&vlpcfg>;",
                    "mediatek,bus-prot = <&emi_nemicfg_ao>;")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("phandle sequence", out)

    def test_flip_scpsys_okay_fails(self):
        p = self.tmp / SCPSYS
        head, sep, tail = p.read_text().partition("\nscpsys:")
        p.write_text(head + sep + tail.replace(
            'status = "disabled";', 'status = "okay";', 1))
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("scpsys status flip", out)

    def test_flip_hfrpsys_okay_fails(self):
        p = self.tmp / SCPSYS
        t = p.read_text()
        head, sep, tail = t.partition("\nhfrpsys:")
        p.write_text(head + sep + tail.replace(
            'status = "disabled";', 'status = "okay";', 1))
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("hfrpsys status flip", out)

    def test_override_okay_fails(self):
        p = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
        p.write_text(p.read_text() + '\n&scpsys {\n\tstatus = "okay";\n};\n')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("flip_attempts", out)

    def test_missing_status_is_okay_and_fails(self):
        p = self.tmp / SCPSYS
        head, sep, tail = p.read_text().partition("\nscpsys:")
        p.write_text(head + sep + tail.replace(
            '\tstatus = "disabled";\n', "", 1))
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)

    def test_lying_ported_define_fails(self):
        self.mutate(HEADER, "#define MT6899_BP_PORTED_STEPS\t\t62",
                    "#define MT6899_BP_PORTED_STEPS\t\t61")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("!= counted 62", out)

    def test_enable_allowed_without_bp_fails(self):
        # registry/manifest ja provam 62/62 na base: "sem bp" aqui
        # e phandle EMI faltante num controlador + ENABLE=1
        self.mutate(SCPSYS,
                    "mediatek,bus-prot = <&infra_ifrbus_ao>, "
                    "<&emi_nemicfg_ao>,\n\t\t\t    "
                    "<&emi_semicfg_ao>, <&vlpcfg>;",
                    "mediatek,bus-prot = <&infra_ifrbus_ao>, "
                    "<&vlpcfg>;")
        self.mutate(HEADER, "#define MT6899_SCPSYS_ENABLE_ALLOWED\t0",
                    "#define MT6899_SCPSYS_ENABLE_ALLOWED\t1")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("ENABLE_ALLOWED=1 but bp_cfg incomplete", out)

    def test_hwv_domain_on_direct_ctl_fails(self):
        self.mutate(SCPSYS, "power-domain@13 {",
                    "power-domain@1 {\n\t\treg = <1>;\t/* isp-vcore HWV */\n"
                    "\t};\n\n\tpower-domain@13 {")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("HW-voter/mm-infra", out)

    def test_domain_outside_id_space_fails(self):
        self.mutate(SCPSYS, "reg = <24>;", "reg = <25>;")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("outside HFRP id space", out)

    # --- lane11: bypasses provados rc=0 no checker anterior ---
    def test_dup_status_disabled_then_okay_fails(self):
        p = self.tmp / SCPSYS
        head, sep, tail = p.read_text().partition("\nscpsys:")
        p.write_text(head + sep + tail.replace(
            'status = "disabled";',
            'status = "disabled";\n\tstatus = "okay";', 1))
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("duplicate status", out)

    def test_override_outside_mt6899_glob_fails(self):
        d = self.tmp / "arch/arm64/boot/dts/mediatek"
        (d / "rodin-board.dts").write_text(
            '&scpsys {\n\tstatus = "okay";\n};\n')
        (d / "mt6899-rodin.dtso").write_text(
            '&hfrpsys {\n\tstatus = "okay";\n};\n')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("rodin-board.dts", out)
        self.assertIn("mt6899-rodin.dtso", out)

    def test_reopen_by_unit_address_fails(self):
        p = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
        p.write_text(p.read_text() +
                     "/ { soc { power-controller@1c001000 {"
                     ' status = "okay"; }; }; };\n')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("reopened", out)

    def test_indexed_bp_cfg_and_registry_bus_prot_fail(self):
        self.mutate(HEADER, '\t.name = "md",',
                    '\t.name = "md",\n\t.bp_cfg[0] = '
                    '{ .block = 0, .mask = 0xc0 },')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("bypass", out)

    def test_upstream_block_remap_fails(self):
        self.mutate(REGISTRY, "[MT6899_BP_REGMAP_EMI_NEMICFG_AO] = -1,",
                    "[MT6899_BP_REGMAP_EMI_NEMICFG_AO] = 0,")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("remapped without proof", out)

    def test_duplicate_enable_define_fails(self):
        self.mutate(HEADER, "#define MT6899_SCPSYS_ENABLE_ALLOWED\t0",
                    "#define MT6899_SCPSYS_ENABLE_ALLOWED\t0\n"
                    "#define MT6899_SCPSYS_ENABLE_ALLOWED\t1")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("redefinition bypass", out)

    def test_fake_sha_and_no_emi_steps_cannot_flip(self):
        steps = synthetic_steps()
        for s in steps:  # zera EMI: tudo infra, sha inventado
            s["regmap"], s["_enum"] = REGMAP_NAMES[0], REGMAP_ENUMS[0]
        self.install_steps(steps, sha="a" * 64)
        self.enable_flip()
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("sha256 != pinned", out)

    def test_emi_step_off_md_and_offset_outside_window_fail(self):
        steps = synthetic_steps(3)
        steps[1]["domain"] = "MT6899_POWER_DOMAIN_CONN"
        steps[2]["set"] = 0x8000
        self.install_steps(steps)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("only on md", out)
        self.assertIn("outside regmap window", out)

    def test_step_on_no_bp_domain_and_ref_past_eof_fail(self):
        steps = synthetic_steps(1)
        steps[0]["ctrl"] = "HFRP"
        steps[0]["domain"] = "MT6899_POWER_DOMAIN_DP_TX"
        steps[0]["vendor_ref"] = "mtk-scpsys-mt6899.c:99999"
        self.install_steps(steps)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("no vendor bp_table", out)
        self.assertIn("vendor_ref", out)

    # --- power01: registry completo nao habilita; syscon/wiring ---
    def test_syscon_flip_and_override_fail(self):
        self.mutate(SCPSYS, 'status = "disabled";', 'status = "okay";')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("syscon flip", out)

    def test_syscon_override_okay_fails(self):
        p = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
        p.write_text(p.read_text() +
                     '&emi_nemicfg_ao {\n\tstatus = "okay";\n};\n')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("syscon flip", out)

    def test_access_controllers_and_busprot_override_fail(self):
        p = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
        p.write_text(p.read_text() +
                     '&scpsys {\n\taccess-controllers = '
                     '<&emi_nemicfg_ao>;\n\tmediatek,bus-prot = '
                     '<&emi_nemicfg_ao>;\n};\n')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("access-controllers wired", out)
        self.assertIn("mediatek,bus-prot in override", out)

    def test_delete_property_status_fails(self):
        p = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
        p.write_text(p.read_text() +
                     '&scpsys {\n\t/delete-property/ status;\n};\n')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("/delete-property/ status", out)

    def test_emi_ignore_clr_ack_true_fails(self):
        steps = synthetic_steps()
        steps[0]["ignore_clr_ack"] = True  # EMI nemi espera ack
        self.install_steps(steps)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("EMI step must wait", out)

    def test_ignore_flag_manifest_mismatch_fails(self):
        steps = synthetic_steps()
        man = [dict(s) for s in steps]
        man[5]["ignore_clr_ack"] = not man[5]["ignore_clr_ack"]
        self.install_steps(steps, manifest_steps=man)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("registry/manifest mismatch", out)

    def test_syscon_reg_tamper_fails(self):
        self.mutate(SCPSYS, "reg = <0 0x10270000 0 0x1000>;",
                    "reg = <0 0x10270000 0 0x2000>;")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("syscon emi_nemicfg_ao: reg", out)

    # --- lane noite-2142/03: forma/ordem dos phandles EMI ---
    def test_busprot_emi_nemi_semi_swap_fails(self):
        self.mutate(SCPSYS,
                    "<&infra_ifrbus_ao>, <&emi_nemicfg_ao>,",
                    "<&infra_ifrbus_ao>, <&emi_semicfg_ao>,")
        self.mutate(SCPSYS,
                    "<&emi_semicfg_ao>, <&vlpcfg>;",
                    "<&emi_nemicfg_ao>, <&vlpcfg>;")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("phandle sequence", out)

    def test_busprot_duplicate_and_extra_phandle_fail(self):
        self.mutate(SCPSYS, "<&emi_semicfg_ao>, <&vlpcfg>;",
                    "<&emi_semicfg_ao>, <&vlpcfg>, <&vlpcfg>;")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("phandle sequence", out)

    def test_busprot_phandle_with_arg_cell_fails(self):
        self.mutate(SCPSYS, "<&emi_nemicfg_ao>,",
                    "<&emi_nemicfg_ao 1>,")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("not a plain phandle list", out)

    def test_busprot_single_cell_form_passes(self):
        # forma <&a &b &c &d> (sem virgulas) segue aceita
        p = self.tmp / SCPSYS
        t = p.read_text()
        old = ("mediatek,bus-prot = <&infra_ifrbus_ao>, "
               "<&emi_nemicfg_ao>,\n\t\t\t    <&emi_semicfg_ao>, "
               "<&vlpcfg>;")
        self.assertIn(old, t)
        p.write_text(t.replace(
            old,
            "mediatek,bus-prot = <&infra_ifrbus_ao "
            "&emi_nemicfg_ao &emi_semicfg_ao &vlpcfg>;"))
        rc, out = self.run_checker()
        self.assertEqual(rc, 0, out)

    def test_missing_registry_is_bad_input(self):
        (self.tmp / REGISTRY).unlink()
        rc, out = self.run_checker()
        self.assertEqual(rc, 2, out)
        self.assertIn("BAD-INPUT", out)

    # --- noite-0112/03: mutantes que escapavam rc=0 ---
    def test_alias_controller_override_okay_fails(self):
        self.mutate(SCPSYS, "\nscpsys: power-controller@",
                    "\npwr_alias: scpsys: power-controller@")
        p = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
        p.write_text(p.read_text() + '&pwr_alias { status = "okay"; };\n')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("status flip", out)

    def test_syscon_reopen_by_unit_fails(self):
        p = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
        p.write_text(p.read_text() +
                     'emi2: syscon@10270000 { status = "okay"; };\n')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("reopened", out)

    def test_alias_syscon_override_okay_fails(self):
        self.mutate(SCPSYS, "\nemi_nemicfg_ao: syscon@",
                    "\nemi_alias: emi_nemicfg_ao: syscon@")
        p = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
        p.write_text(p.read_text() + '&emi_alias { status = "okay"; };\n')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("syscon flip", out)

    def test_busprot_in_child_domain_fails(self):
        self.mutate(SCPSYS,
                    "\tmediatek,bus-prot = <&infra_ifrbus_ao>, "
                    "<&emi_nemicfg_ao>,\n\t\t\t    "
                    "<&emi_semicfg_ao>, <&vlpcfg>;\n", "")
        self.mutate(SCPSYS, "\tpower-domain@0 {\n\t\treg = <0>;",
                    "\tpower-domain@0 {\n\t\tmediatek,bus-prot = "
                    "<&infra_ifrbus_ao>, <&emi_nemicfg_ao>, "
                    "<&emi_semicfg_ao>, <&vlpcfg>;\n\t\treg = <0>;")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("em filho power-domain", out)

    # --- reposicao-1312/03: ordem dos steps BP ---
    def test_emi_step_order_swap_registry_fails(self):
        # trocar EMI-nemi/EMI-semi so no registry: tuplas iguais,
        # ordem de protect ao desligar o md errada (semi->nemi)
        steps = synthetic_steps()
        steps[0], steps[1] = steps[1], steps[0]
        man = synthetic_steps()
        self.install_steps(steps, manifest_steps=man)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("step order mismatch", out)

    def test_emi_step_order_swap_both_fails(self):
        # trocar nos dois: sequencia bate, vendor_ref denuncia
        steps = synthetic_steps()
        steps[0], steps[1] = steps[1], steps[0]
        self.install_steps(steps)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("vendor_ref sequence", out)


if __name__ == "__main__":
    unittest.main()
