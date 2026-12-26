"""Lane 50: checker positivo + negativos fail-closed (memoria)."""
import importlib.util
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PATCHES = ROOT / "patches/rodin"

spec = importlib.util.spec_from_file_location(
    "check_ports", ROOT / "scripts/check-rodin-display-ports.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

TEXTS = [
    (ROOT / "Documentation/devicetree/bindings/display/"
     "mediatek,mt6899-disp-pipeline.yaml").read_text(),
    (ROOT / "arch/arm64/boot/dts/mediatek/"
     "mt6899-rodin-display-ports-shape.dts").read_text(),
    next(PATCHES.glob("0119*.patch")).read_text(),
    next(PATCHES.glob("0120*.patch")).read_text(),
    next(PATCHES.glob("0121*.patch")).read_text(),
]


def mutated(idx, old, new):
    texts = list(TEXTS)
    assert old in texts[idx], f"{old!r} nao achado no texto {idx}"
    texts[idx] = texts[idx].replace(old, new, 1)
    return mod.check_texts(*texts)[0]


def test_positivo():
    assert mod.check_texts(*TEXTS)[0] == 0
    rc = subprocess.run(
        [sys.executable,
         str(ROOT / "scripts/check-rodin-display-ports.py"),
         "--root", str(ROOT), "--patches", str(PATCHES)],
        capture_output=True, text=True)
    assert rc.returncode == 0, rc.stdout + rc.stderr


def test_flip_ovl_falha():
    assert mutated(1, 'mediatek,larb = <&smi_larb0 1>, '
                      '<&smi_larb1 32>;\n\t\tstatus = "disabled";',
                   'mediatek,larb = <&smi_larb0 1>, '
                   '<&smi_larb1 32>;\n\t\tstatus = "okay";') != 0


def test_grafo_quebrado_falha():
    assert mutated(1, "remote-endpoint = <&dsc_in>;",
                   "remote-endpoint = <&dsi_in>;") != 0


def test_clock_inventado_falha():
    assert mutated(1, "clocks = <&ovlsys_config_clk 9>;",
                   "clocks = <&ovlsys_config_clk 10>;") != 0


def test_reg_inventado_falha():
    assert mutated(1, "reg = <0x0 0x14402000 0x0 0x1000>;",
                   "reg = <0x0 0x14403000 0x0 0x1000>;") != 0


def test_irq_inventada_falha():
    assert mutated(1, "interrupts = <0 481 4>;",
                   "interrupts = <0 482 4>;") != 0


def test_bloco_inventado_falha():
    assert mutated(1, 'compatible = "mediatek,mt6899-disp-dsc";',
                   'compatible = "mediatek,mt6899-disp-rdma";') != 0


def test_mutex_com_ports_falha():
    assert mutated(1, "power-domains = <&hfrpsys 21>;",
                   "power-domains = <&hfrpsys 21>;\n\t\tports { };") != 0


def test_dsc_com_power_domain_falha():
    assert mutated(1, "clocks = <&dispsys1_config_clk 21>;",
                   "clocks = <&dispsys1_config_clk 21>;\n"
                   "\t\tpower-domains = <&hfrpsys 23>;") != 0


def test_binding_aberto_falha():
    assert mutated(0, "additionalProperties: false",
                   "additionalProperties: true") != 0


def test_binding_sem_compatible_falha():
    assert mutated(0, "- mediatek,mt6899-disp-ovl\n",
                   "- mediatek,mt6899-disp-ovl2\n") != 0


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
