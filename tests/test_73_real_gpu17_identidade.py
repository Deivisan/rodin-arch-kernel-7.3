#!/usr/bin/env python3
"""GPU Mali MT6899 (issue #17): identidade fail-closed, Panthor only.

NAO-FLASHABLE / HW=0.  A identidade exata (G615 x G720) NAO esta
confirmada -- nenhuma leitura de GPU ID em hardware no 7.3 -- entao
nenhum arquivo alvo pode cravar modelo: nem titulo de binding, nem
compatible, nem comentario afirmativo, nem identity_confirmed=1.
O que esta provado e so familia/caminho: Valhall CSF = Panthor,
nunca Panfrost (JM).  Este teste le os arquivos reais, compila o
gate do .h num harness host e executa mutantes: Panfrost ligado,
modelo cravado, flip okay, gate removido e provider sem guard tem
que REPROVAR.  Baseline tem que passar.

Uso: python3 -m pytest tests/test_73_real_gpu17_identidade.py
     (ou unittest; GPU17_ROOT aponta a raiz se fora do repo)
"""
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(os.environ.get(
    "GPU17_ROOT", pathlib.Path(__file__).resolve().parents[1]))

FILES = {
    "c": "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.c",
    "h": "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.h",
    "kconfig": "drivers/gpu/rodin-mt6899-gpu/Kconfig",
    "makefile": "drivers/gpu/rodin-mt6899-gpu/Makefile",
    "makefile_frag": "drivers/gpu/Makefile.rodin-mt6899-gpu",
    "binding": "Documentation/devicetree/bindings/gpu/"
               "mediatek,mt6899-mali.yaml",
    "dtsi": "arch/arm64/boot/dts/mediatek/mt6899-gpu.dtsi",
    "fragment": "arch/arm64/configs/rodin-73-gpu-panthor.config",
    "doc": "docs/subsystems/gpu.md",
    "checker_disabled": "scripts/check-rodin-gpu-mali-disabled.py",
    "checker_guard": "scripts/check-rodin-gpu-provider-guard.py",
    "fw_fragment": "arch/arm64/configs/rodin-73-firmware.config",
}
PROVIDERS = ("power-domains", "clocks", "operating-points-v2",
             "iommus", "mali-supply")
# Afirmacao de modelo: "Mali-G720", "G720 GPU/CSF", compatible com
# modelo, titulo com modelo.  Mencao honesta e so a forma divergente
# "G615 x G720" / "between G615 and G720" com unconfirmed por perto,
# validada a parte; qualquer outra ocorrencia reprova.
MODEL_CLAIM = re.compile(
    r"mali[- ]?g(615|720)\b|g(615|720)\s+(gpu|csf)\b|"
    r"compatible[^\n]*g(615|720)|title:[^\n]*g(615|720)", re.I)
HONEST = re.compile(
    r"g615\s*x\s*g720|between g615 and g720|"
    r"diverge between g615|g615 and\s*\n?\s*g720", re.I)


def load(root=ROOT):
    return {k: (root / v).read_text() for k, v in FILES.items()}


def check(t):
    """Retorna lista de violacoes (vazia = PASS)."""
    bad = []
    for k, text in t.items():
        if not text.strip():
            bad.append(f"{k}: vazio")
    if bad:
        return bad
    joined = "\n".join(t.values())
    # 1. Nenhum modelo cravado; mencao so na forma divergente.
    for k, text in t.items():
        for m in MODEL_CLAIM.finditer(text):
            bad.append(f"{k}: modelo cravado {m.group(0)!r}")
        for m in re.finditer(r"g(615|720)", text, re.I):
            window = text[max(0, m.start() - 90):m.end() + 90]
            if not HONEST.search(window):
                bad.append(f"{k}: mencao a modelo fora da forma "
                           f"divergente: {window.strip()[:70]!r}")
    if "unconfirmed" not in t["h"] or "#17" not in t["h"]:
        bad.append("h: gate sem identidade nao-confirmada/#17")
    # 2. Gate de identidade: campo, ordem (antes dos providers),
    #    sem setter verdadeiro em lugar nenhum.
    if "int identity_confirmed;" not in t["h"]:
        bad.append("h: sem campo identity_confirmed")
    gate = t["h"][t["h"].find("rodin_mt6899_gpu_probe_gate"):]
    id_at = gate.find("if (!deps->identity_confirmed)")
    prov_at = gate.find("if (!deps->power_domain_present)")
    if id_at < 0 or prov_at < 0 or id_at > prov_at:
        bad.append("h: gate de identidade ausente ou apos providers")
    if not re.search(r"if \(!deps->identity_confirmed\)\s*"
                     r"return -RODIN_GPU_EOPNOTSUPP;", gate):
        bad.append("h: identidade nao recusa com -EOPNOTSUPP")
    if re.search(r"identity_confirmed\s*=\s*1|identity_confirmed\s*=\s*true",
                 joined):
        bad.append("identidade forcada verdadeira sem prova")
    if "gpu.deps.identity_confirmed = 0;" not in t["c"]:
        bad.append("c: probe nao fixa identidade nao-confirmada")
    # 3. Validacao DT reg/IRQ + 5 providers nomeados, gate por ultimo,
    #    nenhum sucesso, nenhum token de HW.
    for needle in ("rodin_mt6899_gpu_node_valid(np)",
                   "rodin_mt6899_gpu_reg_valid(np)",
                   "rodin_mt6899_gpu_irq_valid(np)",
                   "of_irq_count(np) != RODIN_GPU_IRQ_COUNT",
                   "of_node_put(args.np)"):
        if needle not in t["c"]:
            bad.append(f"c: sem {needle} (validacao/unwind)")
    for prop in PROVIDERS:
        if f'"{prop}"' not in t["c"]:
            bad.append(f"c: provider {prop} nao resolvido")
        if f"missing provider: {prop}" not in t["c"]:
            bad.append(f"c: provider {prop} sem dev_err nomeado")
    if t["c"].count(".compatible =") != 1 or \
            '"mediatek,mt6899-mali-gpu-skeleton"' not in t["c"]:
        bad.append("c: of_match != 1 compatible skeleton generico")
    if re.search(r"return\s*\(?\s*0\s*\)?\s*;", t["c"] + t["h"]):
        bad.append("c/h: return 0 (sucesso proibido no skeleton)")
    for tok in ("ioremap", "readl", "writel", "clk_enable",
                "regulator_enable", "request_firmware",
                "platform_get_resource", "drm_dev_register"):
        if tok in t["c"] or tok in t["h"]:
            bad.append(f"c/h: token de HW {tok}")
    # 4. Anti-Panfrost: Kconfig depends, fragmento pinado, sem select.
    if "depends on OF && !DRM_PANFROST" not in t["kconfig"]:
        bad.append("kconfig: sem guarda !DRM_PANFROST")
    if re.search(r"^\s*(select|imply)\b", t["kconfig"], re.M):
        bad.append("kconfig: select/imply liga simbolo sem prova")
    if not re.search(r"^\s*default n\s*$", t["kconfig"], re.M):
        bad.append("kconfig: sem default n")
    frag = t["fragment"]
    for pin in ("CONFIG_DRM_PANTHOR=m",
                "# CONFIG_DRM_PANFROST is not set",
                "# CONFIG_DRM_LIMA is not set",
                "# CONFIG_RODIN_MT6899_GPU is not set"):
        if frag.count(pin) != 1:
            bad.append(f"fragmento: pin {pin!r} != 1x")
    if re.search(r"CONFIG_DRM_(PANFROST|LIMA)=[ym]|"
                 r"CONFIG_DRM_PANTHOR=y|CONFIG_RODIN_MT6899_GPU=[ym]",
                 frag):
        bad.append("fragmento: driver errado/builtin ligado")
    # 5. DT/binding disabled, compatible generico honesto, sem flip.
    dtsi = re.sub(r"/\*.*?\*/|//[^\n]*", "", t["dtsi"], flags=re.S)
    if dtsi.count('status = "disabled";') != 1 or '"okay"' in dtsi:
        bad.append("dtsi: no gpu nao esta disabled unico")
    if '"mediatek,mt6899-mali", "arm,mali-valhall-csf"' not in dtsi:
        bad.append("dtsi: compatible generico CSF derivou")
    for prop in PROVIDERS + ("operating-points-v2",):
        if re.search(rf"^\s*{re.escape(prop)}\s*=", dtsi, re.M):
            bad.append(f"dtsi: provider {prop} meio-ligado disabled")
    if "const: mediatek,mt6899-mali" not in t["binding"] or \
            "const: arm,mali-valhall-csf" not in t["binding"]:
        bad.append("binding: compatible generico derivou")
    if "model unconfirmed" not in t["binding"]:
        bad.append("binding: titulo nao declara modelo nao confirmado")
    # 6. Firmware fail-closed: CSF fw (mali_csffw) e por arch do
    #    modelo -- cravar arch/nome antes da identidade (#17) ou
    #    embutir via EXTRA_FIRMWARE/firmware-name e claim de modelo.
    #    Sem consumidor provado: nenhum pin de fw, loader helper off.
    if re.search(r"mali_csffw|csffw|EXTRA_FIRMWARE|firmware-name",
                 joined, re.I):
        bad.append("firmware CSF cravado sem identidade provada (#17)")
    for pin in ("# CONFIG_FW_LOADER_USER_HELPER is not set",
                "# CONFIG_EFI_CAPSULE_LOADER is not set",
                "# CONFIG_GOOGLE_FIRMWARE is not set"):
        if t["fw_fragment"].count(pin) != 1:
            bad.append(f"fw_fragment: pin {pin!r} != 1x")
    if re.search(r"CONFIG_(FW_LOADER_USER_HELPER|EFI_CAPSULE_LOADER|"
                 r"GOOGLE_FIRMWARE)=[ym]", t["fw_fragment"]):
        bad.append("fw_fragment: loader de firmware ligado")
    # 7. Makefiles: obj unico do skeleton, nada a mais ligado.
    if t["makefile"].count(
            "obj-$(CONFIG_RODIN_MT6899_GPU) += rodin_mt6899_gpu.o") != 1:
        bad.append("makefile: obj skeleton != 1")
    if t["makefile_frag"].count(
            "obj-$(CONFIG_RODIN_MT6899_GPU) += rodin-mt6899-gpu/") != 1:
        bad.append("makefile_frag: obj skeleton != 1")
    return bad


HARNESS = r"""
#include <stdio.h>
#include "rodin_mt6899_gpu.h"
static int fails;
static void expect(const char *name, struct rodin_mt6899_gpu_deps d,
		   int want)
{
	int got = rodin_mt6899_gpu_probe_gate(&d);
	if (got != want) {
		printf("FAIL %s got %d want %d\n", name, got, want);
		fails++;
	} else {
		printf("PASS %s = %d\n", name, got);
	}
}
int main(void)
{
	struct rodin_mt6899_gpu_deps none = { 0 };
	struct rodin_mt6899_gpu_deps all = { 1, 1, 1, 1, 1, 1, 1, 1, 1 };
	struct rodin_mt6899_gpu_deps d;
	if (rodin_mt6899_gpu_probe_gate(0) != -19) fails++;
	expect("nada-presente-identidade-primeiro", none, -95);
	d = all; d.identity_confirmed = 0;
	expect("providers-ok-identidade-nao", d, -95);
	d = all; d.node_valid = 0;
	expect("no-invalido", d, -22);
	d = all; d.reg_valid = 0;
	expect("reg-invalido", d, -22);
	d = all; d.irq_valid = 0;
	expect("irq-invalido", d, -22);
	d = all; d.power_domain_present = 0;
	expect("sem-power-domain", d, -517);
	d = all; d.clk_present = 0;
	expect("sem-clocks", d, -517);
	d = all; d.opp_table_present = 0;
	expect("sem-opp", d, -517);
	d = all; d.iommu_present = 0;
	expect("sem-iommu", d, -517);
	d = all; d.supply_present = 0;
	expect("sem-mali-supply", d, -517);
	expect("tudo-presente-ainda-fechado", all, -95);
	printf(fails ? "HARNESS FAIL %d\n" : "HARNESS PASS\n", fails);
	return fails != 0;
}
"""


class Gpu17Identidade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texts = load()

    def mutant(self, key, old, new):
        t = dict(self.texts)
        self.assertIn(old, t[key], f"mutacao nao aplicada em {key}")
        t[key] = t[key].replace(old, new, 1)
        self.assertNotEqual(t[key], self.texts[key])
        return t

    def test_baseline_passa(self):
        self.assertEqual(check(self.texts), [])

    def test_mutantes_reprovam(self):
        cases = {
            "panfrost-ligado": ("fragment",
                "# CONFIG_DRM_PANFROST is not set",
                "CONFIG_DRM_PANFROST=m"),
            "panthor-builtin": ("fragment", "CONFIG_DRM_PANTHOR=m",
                                "CONFIG_DRM_PANTHOR=y"),
            "skeleton-ligado": ("fragment",
                "# CONFIG_RODIN_MT6899_GPU is not set",
                "CONFIG_RODIN_MT6899_GPU=y"),
            "modelo-g720-cravado-binding": ("binding",
                "title: MediaTek MT6899 Mali Valhall CSF GPU "
                "(model unconfirmed)",
                "title: MediaTek MT6899 Mali-G720 GPU"),
            "modelo-g615-cravado-dtsi": ("dtsi",
                "Mali Valhall CSF GPU", "Mali-G615 GPU"),
            "compatible-modelo": ("dtsi",
                '"mediatek,mt6899-mali", "arm,mali-valhall-csf"',
                '"mediatek,mt6899-mali", "arm,mali-g720"'),
            "identidade-forcada": ("c",
                "gpu.deps.identity_confirmed = 0;",
                "gpu.deps.identity_confirmed = 1;"),
            "gate-identidade-removido": ("h",
                "\tif (!deps->identity_confirmed)\n"
                "\t\treturn -RODIN_GPU_EOPNOTSUPP;\n", ""),
            "sem-guard-supply": ("c",
                'rodin_mt6899_gpu_provider_resolves(np, "mali-supply",\n'
                '\t\t\t\t\t\t   NULL)',
                "true"),
            "sem-validacao-no": ("c",
                "gpu.deps.node_valid = "
                "rodin_mt6899_gpu_node_valid(np);", ""),
            "sem-validacao-reg": ("c",
                "rodin_mt6899_gpu_reg_valid(np)", "true"),
            "flip-okay": ("dtsi", 'status = "disabled";',
                          'status = "okay";'),
            "kconfig-sem-anti-panfrost": ("kconfig",
                "depends on OF && !DRM_PANFROST", "depends on OF"),
            "kconfig-select-panfrost": ("kconfig", "\tdefault n",
                "\tselect DRM_PANFROST\n\tdefault n"),
            "kconfig-default-y": ("kconfig", "\tdefault n",
                                  "\tdefault y"),
            "doc-modelo-g720-cravado": ("doc",
                "Identidade NAO confirmada (G615 x G720, issue #17, HW=0, sem leitura\nde GPU ID): so a familia Valhall CSF esta provada, entao o",
                "Decisao: Mali-G720 e Valhall CSF, entao o"),
            "checker-modelo-g720-cravado": ("checker_guard",
                "Modelo G615 x G720 NAO confirmado (#17);\nValhall CSF = Panthor",
                "Mali-G720 CSF = Panthor"),
            "csffw-arch-cravada": ("fragment", "CONFIG_DRM_PANTHOR=m",
                'CONFIG_DRM_PANTHOR=m\nCONFIG_EXTRA_FIRMWARE='
                '"arm/mali/arch10.12/mali_csffw.bin"'),
            "firmware-name-dtsi": ("dtsi", 'status = "disabled";',
                'firmware-name = "arm/mali/arch10.12/mali_csffw.bin";'
                '\n\tstatus = "disabled";'),
            "fw-helper-ligado": ("fw_fragment",
                "# CONFIG_FW_LOADER_USER_HELPER is not set",
                "CONFIG_FW_LOADER_USER_HELPER=y"),
            "probe-sucesso": ("c",
                "return rodin_mt6899_gpu_probe_gate(&gpu.deps);",
                "return 0;"),
        }
        for name, (key, old, new) in cases.items():
            with self.subTest(mutante=name):
                bad = check(self.mutant(key, old, new))
                self.assertTrue(bad, f"mutante {name} PASSOU: {bad}")
                print(f"mutante {name}: FAIL como esperado "
                      f"({bad[0]})")

    def test_gate_host_executado(self):
        cc = shutil.which("cc") or shutil.which("gcc")
        self.assertIsNotNone(cc, "sem compilador host p/ harness")
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            (td / "rodin_mt6899_gpu.h").write_text(self.texts["h"])
            (td / "harness.c").write_text(HARNESS)
            build = subprocess.run(
                [cc, "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-o", str(td / "harness"), str(td / "harness.c")],
                capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(td / "harness")],
                                 capture_output=True, text=True)
            print(run.stdout, end="")
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn("HARNESS PASS", run.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
