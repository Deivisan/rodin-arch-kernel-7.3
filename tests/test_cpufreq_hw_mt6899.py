#!/usr/bin/env python3
# Fail-closed consistency checks for MT6899 cpufreq-hw driver data.
# NAO-FLASHABLE: proves source consistency only, no hardware claim.
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DRIVER = (ROOT / "drivers/cpufreq/mediatek-cpufreq-hw.c").read_text()
DTSI = (ROOT / "arch/arm64/boot/dts/mediatek/mt6899-opp-cpufreq.dtsi").read_text()
BINDING = (ROOT / "Documentation/devicetree/bindings/cpufreq"
           / "mediatek,mt6899-cpufreq-hw.yaml").read_text()
HYBRID = (ROOT / "Documentation/devicetree/bindings/cpufreq"
          / "mediatek,cpufreq-hybrid.yaml").read_text()


def variant_block(name):
    m = re.search(name + r"\s*=\s*\{(.*?)\n\};", DRIVER, re.S)
    assert m, name
    return m.group(1)


class Mt6899Variant(unittest.TestCase):
    def test_offsets_match_vendor_and_fit_domain(self):
        blk = variant_block("cpufreq_mtk_mt6899_variant")
        offs = dict(re.findall(r"\[(REG_\w+)\]\s*=\s*(0x[0-9a-f]+)", blk))
        self.assertEqual(
            {k: int(v, 16) for k, v in offs.items()},
            {"REG_FREQ_LUT_TABLE": 0x0, "REG_FREQ_ENABLE": 0x84,
             "REG_FREQ_PERF_STATE": 0x88, "REG_FREQ_HW_STATE": 0x8C,
             "REG_EM_POWER_TBL": 0x90, "REG_FREQ_LATENCY": 0x114})
        # Every register must lie inside one 0x120 domain bank;
        # EM table holds up to 32 rows of 4 bytes from 0x90.
        for v in offs.values():
            self.assertLess(int(v, 16), 0x120)
        self.assertLessEqual(0x90 + 32 * 4, 0x120)

    def test_flags(self):
        blk = variant_block("cpufreq_mtk_mt6899_variant")
        self.assertIn(".perf_state_is_freq = true", blk)
        self.assertIn(".no_cpu_supply = true", blk)
        self.assertNotIn("is_hybrid_dvfs = true", blk)

    def test_compatible_everywhere(self):
        for text in (DRIVER, DTSI, BINDING):
            self.assertIn("mediatek,mt6899-cpufreq-hw", text)
        self.assertIn("&cpufreq_mtk_mt6899_variant", DRIVER)

    def test_three_domains_disabled(self):
        self.assertEqual(DTSI.count('status = "disabled"'),
                         DTSI.count("status ="))
        for addr in ("0x0c0dd360", "0x0c0dd480", "0x0c0dd5a0",
                     "0x0c068200", "0x0c068220", "0x0c0de474"):
            self.assertIn(addr, DTSI)
        code = re.sub(r"/\*.*?\*/", "", DTSI, flags=re.S)
        self.assertNotIn('"okay"', code)

    def test_no_invented_opp(self):
        code = re.sub(r"/\*.*?\*/", "", DTSI, flags=re.S)
        self.assertNotRegex(code, r"operating-points|opp-hz\s*=")


    def test_binding_forte(self):
        # reg-names pinado como required, nao so descrito
        req = BINDING.split("required:")[1].split("unevaluatedProperties")[0]
        for item in ("compatible", "reg", "reg-names",
                     '"#performance-domain-cells"', "status"):
            self.assertIn(item, req)
        self.assertIn("unevaluatedProperties: false", BINDING)
        self.assertNotIn("additionalProperties", BINDING)
        for name in ("performance-domain0", "performance-domain1",
                     "performance-domain2"):
            self.assertIn(f"const: {name}", BINDING)
            self.assertIn(f'"{name}"', DTSI)

    def test_binding_contagens_explicitas_e_mutante(self):
        # Contrato forte: reg/reg-names com tupla items de
        # exatamente 3+3 (nr_domains=3 no driver; 4o reg seria
        # outro bloco, FDVFS e no separado) e sem min/maxItems
        # redundantes (dt-doc-validate reprova min/max junto a
        # lista items fixa), status disabled pinado e nenhuma
        # propriedade nao avaliada.
        def forte(texto):
            for prop in ("reg", "reg-names"):
                m = re.search(r"(?m)^  " + prop + r":\n(.*?)(?=^  \S|\Z)",
                              texto, re.S)
                if not m or "minItems" in m.group(1) \
                        or "maxItems" in m.group(1) \
                        or m.group(1).count("      - ") != 3:
                    return False
            return ("unevaluatedProperties: false" in texto
                    and re.search(r"(?m)^  status:\n    const: disabled$",
                                  texto) is not None)

        self.assertTrue(forte(BINDING))
        # Mutantes executados: cada enfraquecimento tem de reprovar.
        mutantes = [
            BINDING.replace("      - description: OPP table and control"
                            " for performance domain 2\n", "", 1),
            BINDING.replace("  reg:\n", "  reg:\n    maxItems: 3\n", 1),
            BINDING.replace("const: disabled", "const: okay"),
            BINDING.replace("unevaluatedProperties: false",
                            "additionalProperties: false"),
        ]
        for mutante in mutantes:
            self.assertNotEqual(mutante, BINDING)
            self.assertFalse(forte(mutante))

    def test_hybrid_status_nao_rejeitado(self):
        # unevaluatedProperties:false sem status rejeitava o DTS real;
        # coord05 pinou status const disabled + required (HW=0)
        self.assertIn("unevaluatedProperties: false", HYBRID)
        self.assertRegex(HYBRID, r"(?m)^  status:\n    const: disabled$")
        req = HYBRID.split("required:")[1].split("allOf:")[0]
        self.assertIn("- status", req)
        self.assertIn('status = "disabled"', HYBRID)  # exemplo = DTS

    def test_dominio_geometria_dts(self):
        code = re.sub(r"/\*.*?\*/", "", DTSI, flags=re.S)
        node = code.split("performance-controller@c0dd360")[1]
        regs = re.findall(r"<0 (0x[0-9a-f]+) 0 (0x[0-9a-f]+)>",
                          node.split("reg-names")[0])
        self.assertEqual([(int(a, 16), int(s, 16)) for a, s in regs],
                         [(0x0C0DD360, 0x120), (0x0C0DD480, 0x120),
                          (0x0C0DD5A0, 0x120)])
        # bancos contiguos, sem overlap, cabem o mapa (latency 0x114+4)
        for (a, s), (b, _) in zip(regs, regs[1:]):
            self.assertEqual(int(a, 16) + int(s, 16), int(b, 16))
        self.assertGreaterEqual(0x120, 0x114 + 4)

    def test_driver_dados_guardas(self):
        blk = variant_block("cpufreq_mtk_mt6899_variant")
        self.assertIn(".nr_domains = 3", blk)
        self.assertIn(".no_cooling_dev = true", blk)
        # indice de dominio e tamanho da janela validados pre-ioremap
        self.assertIn("nr_domains &&", DRIVER)
        self.assertIn("resource_size(res) <", DRIVER)
        self.assertLess(DRIVER.index("resource_size(res) <"),
                        DRIVER.index("ioremap(res->start"))
        # LUT/EM nao colidem com enable/perf/hw/latency
        self.assertLessEqual(0x00 + 32 * 4, 0x84)
        self.assertLessEqual(0x90 + 32 * 4, 0x114)
        # target/fast_switch nao indexam END
        self.assertIn("index >= (unsigned int)data->nr_opp", DRIVER)

    def test_suspend_gate_fail_closed(self):
        # opp-cpufreq x suspend: MT6899 sem SPM/SCP/wakeup/resume
        # provados recusa suspend/resume no cpufreq; variantes
        # provadas nao herdam a recusa.
        def gate_ok(src):
            mt = variant_block("cpufreq_mtk_mt6899_variant") \
                if src is DRIVER else None
            if mt is None:
                m = re.search(r"cpufreq_mtk_mt6899_variant\s*=\s*"
                              r"\{(.*?)\n\};", src, re.S)
                mt = m.group(1) if m else ""
            others = ""
            for name in ("cpufreq_mtk_base_variant",
                         "cpufreq_mtk_mt8196_variant"):
                m = re.search(name + r"\s*=\s*\{(.*?)\n\};", src, re.S)
                others += m.group(1) if m else "MISSING"
            # Corpo exato por funcao: contagem global de substrings
            # deixava passar inversao (!suspend_unproven -> MT6899
            # retorna 0, fail-open) e remocao do null-guard so no
            # resume (o do suspend mantinha a substring presente).
            def corpo(fn):
                m = re.search(r"static int " + fn +
                              r"\(struct cpufreq_policy \*policy\)\n"
                              r"\{(.*?)\n\}", src, re.S)
                return m.group(1) if m else ""

            esperado = (
                "\n\tstruct mtk_cpufreq_domain *data = "
                "policy->driver_data;\n\n"
                "\tif (!data || !data->parent || "
                "!data->parent->variant)\n"
                "\t\treturn -EINVAL;\n"
                "\tif (data->parent->variant->suspend_unproven)\n"
                "\t\treturn -EOPNOTSUPP;\n"
                "\treturn 0;")
            return (
                ".suspend_unproven = true" in mt
                and "suspend_unproven" not in others
                and ".suspend\t= mtk_cpufreq_hw_suspend" in src
                and ".resume\t\t= mtk_cpufreq_hw_resume" in src
                and corpo("mtk_cpufreq_hw_suspend") == esperado
                and corpo("mtk_cpufreq_hw_resume") == esperado)

        self.assertTrue(gate_ok(DRIVER))
        gate = ("if (data->parent->variant->"
                "suspend_unproven)\n\t\treturn -EOPNOTSUPP;")
        nulo = "if (!data || !data->parent || !data->parent->variant)"
        # ultima ocorrencia = resume (suspend vem antes no arquivo)
        i = DRIVER.rfind(gate)
        resume_ok = DRIVER[:i] + gate.replace("-EOPNOTSUPP", "0") \
            + DRIVER[i + len(gate):]
        j = DRIVER.rfind(nulo)
        resume_sem_nulo = DRIVER[:j] + "if (0)" \
            + DRIVER[j + len(nulo):]
        mutantes = [
            DRIVER.replace("\t.suspend_unproven = true,\n", "", 1),
            DRIVER.replace("\t.suspend\t= mtk_cpufreq_hw_suspend,\n",
                           "", 1),
            DRIVER.replace("\t.resume\t\t= mtk_cpufreq_hw_resume,\n",
                           "", 1),
            # recusa virando sucesso silencioso (suspend e resume)
            DRIVER.replace(gate, gate.replace("-EOPNOTSUPP", "0"), 1),
            resume_ok,
            # inversao: MT6899 (true) passa, provado recusa
            DRIVER.replace("if (data->parent->variant->"
                           "suspend_unproven)",
                           "if (!data->parent->variant->"
                           "suspend_unproven)"),
            DRIVER.replace("if (data->parent->variant->"
                           "suspend_unproven)",
                           "if (!data->parent->variant->"
                           "suspend_unproven)", 1),
            # null-guard removido so no resume / gate inalcancavel
            resume_sem_nulo,
            DRIVER.replace("\tif (!data || !data->parent || "
                           "!data->parent->variant)\n"
                           "\t\treturn -EINVAL;\n"
                           "\tif (data->parent->variant->",
                           "\treturn 0;\n"
                           "\tif (!data || !data->parent || "
                           "!data->parent->variant)\n"
                           "\t\treturn -EINVAL;\n"
                           "\tif (data->parent->variant->", 1),
        ]
        for mutante in mutantes:
            self.assertNotEqual(mutante, DRIVER)
            self.assertFalse(gate_ok(mutante))


    def test_dt_opp_gate_e_args_validados(self):
        # Sem tabela OPP de CPU no vendor: probe MT6899 recusa
        # operating-points/required-opps em DT (no_dt_opp), e o
        # indice de dominio so e lido com args_count==1 e phandle
        # apontando p/ este provider (0 celulas = args[0] lixo de
        # pilha; phandle alheio mapeava banco errado).
        def gate_ok(src):
            m = re.search(r"cpufreq_mtk_mt6899_variant\s*=\s*"
                          r"\{(.*?)\n\};", src, re.S)
            blk = m.group(1) if m else ""
            return (
                ".no_dt_opp = true" in blk
                and "mtk_cpufreq_hw_reject_dt_opp(pdev" in src
                and '"operating-points-v2"' in src
                and '"required-opps"' in src
                and "args.args_count != 1" in src
                and "args.np != dev->of_node" in src
                and src.index("args.args_count != 1")
                < src.index("index = args.args[0];")
                and src.index("mtk_cpufreq_hw_reject_dt_opp(pdev")
                < src.index("cpufreq_register_driver"))

        self.assertTrue(gate_ok(DRIVER))
        mutantes = [
            DRIVER.replace("\t.no_dt_opp = true,\n", "", 1),
            DRIVER.replace("args.args_count != 1 || ", "", 1),
            DRIVER.replace(" || args.np != dev->of_node", "", 1),
            DRIVER.replace("ret = mtk_cpufreq_hw_reject_dt_opp"
                           "(pdev, priv->variant);",
                           "ret = 0;", 1),
        ]
        for mutante in mutantes:
            self.assertNotEqual(mutante, DRIVER)
            self.assertFalse(gate_ok(mutante))


if __name__ == "__main__":
    unittest.main()
