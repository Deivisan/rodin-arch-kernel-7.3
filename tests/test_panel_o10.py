"""Lane 52: checker positivo + negativos fail-closed."""
import importlib.util
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PATCHES = ROOT / "patches/rodin"
LANE50 = (ROOT / "arch/arm64/boot/dts/mediatek/"
          "mt6899-rodin-display-ports-shape.dts")

spec = importlib.util.spec_from_file_location(
    "check_panel", ROOT / "scripts/check-rodin-panel-o10.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

TEXTS = [
    (ROOT / "Documentation/devicetree/bindings/display/"
     "panel/xiaomi,rodin-o10.yaml").read_text(),
    (ROOT / "arch/arm64/boot/dts/mediatek/"
     "mt6899-rodin-panel-o10-shape.dts").read_text(),
    next(PATCHES.glob("0018*.patch")).read_text(),
    next(PATCHES.glob("0067*.patch")).read_text(),
    next(PATCHES.glob("0121*.patch")).read_text(),
    LANE50.read_text(),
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
         str(ROOT / "scripts/check-rodin-panel-o10.py"),
         "--root", str(ROOT), "--patches", str(PATCHES),
         "--lane50-shape", str(LANE50)],
        capture_output=True, text=True)
    assert rc.returncode == 0, rc.stdout + rc.stderr


def test_flip_panel_falha():
    assert mutated(1, 'vibr30-supply = <&mt6368_vibr>;\n'
                      '\t\t\tstatus = "disabled";',
                   'vibr30-supply = <&mt6368_vibr>;\n'
                   '\t\t\tstatus = "okay";') != 0


def test_sem_dvdd_binding_falha():
    # Reintroduz o bug lane40 item6.
    assert mutated(0, "  dvdd-gpios:\n    maxItems: 1",
                   "  dvdd-gpio:\n    maxItems: 1") != 0


def test_dvdd_gpio_errado_falha():
    assert mutated(1, "dvdd-gpios = <&pio 72 0>;",
                   "dvdd-gpios = <&pio 73 0>;") != 0


def test_reset_gpio_errado_falha():
    assert mutated(1, "reset-gpios = <&pio 41 0>;",
                   "reset-gpios = <&pio 42 0>;") != 0


def test_supply_trocado_falha():
    assert mutated(1, "vio18-supply = <&mt6368_vio28>;",
                   "vio18-supply = <&mt6368_vibr>;") != 0


def test_sem_ports_binding_falha():
    # Binding atual: port@0 literal (lane10 noite-2112).
    assert mutated(0, "      port@0:\n", "      port@9:\n") != 0


def test_port_extra_shape_falha():
    assert mutated(1, "\t\t\t\tport@0 {\n\t\t\t\t\treg = <0>;",
                   "\t\t\t\tport@1 {\n\t\t\t\t\treg = <1>;\n"
                   "\t\t\t\t};\n\t\t\t\tport@0 {\n"
                   "\t\t\t\t\treg = <0>;") != 0


def test_grafo_quebrado_falha():
    assert mutated(1, "remote-endpoint = <&dsi_out>;",
                   "remote-endpoint = <&panel_in>;") != 0


def test_timings_inventados_falha():
    assert mutated(1, '\t\t\tstatus = "disabled";\n\n\t\t\tports {',
                   '\t\t\tstatus = "disabled";\n'
                   '\t\t\tdisplay-timings {\n'
                   '\t\t\t\ttiming0 { hactive = <1080>; };\n'
                   '\t\t\t};\n\n\t\t\tports {') != 0


def test_dsc_inventado_falha():
    assert mutated(0, "  display-timings: false",
                   "  slice-width:\n    maxItems: 1\n\n"
                   "  display-timings: false") != 0


def test_binding_aberto_falha():
    assert mutated(0, "unevaluatedProperties: false",
                   "unevaluatedProperties: true") != 0


def test_enum_variante_inventada_falha():
    assert mutated(0, "- xiaomi,rodin-o10-36-02-0b",
                   "- xiaomi,rodin-o10-99-99-9z") != 0


def test_status_okay_no_enum_falha():
    assert mutated(0, "  status:\n    enum:\n      - disabled",
                   "  status:\n    enum:\n      - disabled\n"
                   "      - okay") != 0


def test_status_nao_required_falha():
    assert mutated(0, "  - ports\n  - status\n",
                   "  - ports\n") != 0


def test_port_singular_liberado_falha():
    assert mutated(0, "  port: false",
                   "  port:\n    type: object") != 0


# Drivers-offline-2222 lane1: flip/comentario/grafo/
# override que passavam com rc=0 (substring solta).
def _mutado(idx, txt):
    texts = list(TEXTS)
    assert txt != texts[idx], "mutante nao aplicou"
    texts[idx] = txt
    return mod.check_texts(*texts)[0]


def test_flip_status_ok_override_falha():
    # "ok" e alias DT de enabled; override no fim vence.
    assert _mutado(1, TEXTS[1] + '\n&{/dsi/panel@0} '
                   '{ status = "ok"; };\n') != 0


def test_flip_delete_property_status_falha():
    # Sem status = enabled por padrao.
    assert _mutado(1, TEXTS[1] + "\n&{/dsi/panel@0} "
                   "{ /delete-property/ status; };\n") != 0


def test_exact_so_em_comentario_shape_falha():
    assert mutated(1, "dvdd-gpios = <&pio 72 0>;",
                   "/* dvdd-gpios = <&pio 72 0>; */") != 0


def test_needle_so_em_comentario_binding_falha():
    assert mutated(0, "  dvdd-gpios:\n",
                   "  # dvdd-gpios:\n") != 0


def test_grafo_swap_destinos_falha():
    # Troca preserva o multiset; destino tem que estar
    # dentro do corpo daquele endpoint.
    shape = TEXTS[1].replace("remote-endpoint = <&panel_in>;",
                             "remote-endpoint = <&SWAP>;", 1)
    shape = shape.replace("remote-endpoint = <&dsi_out>;",
                          "remote-endpoint = <&panel_in>;", 1)
    shape = shape.replace("remote-endpoint = <&SWAP>;",
                          "remote-endpoint = <&dsi_out>;", 1)
    assert _mutado(1, shape) != 0


def test_override_supply_e_backlight_falha():
    assert mutated(
        1, '\t\t\tstatus = "disabled";\n\n\t\t\tports {',
        '\t\t\tstatus = "disabled";\n'
        '\t\t\tvio18-supply = <&mt6368_vibr>;\n'
        '\t\t\tbacklight = <&pio>;\n\n\t\t\tports {') != 0


def test_binding_propriedade_extra_falha():
    assert mutated(0, "  port: false",
                   "  vdd-supply:\n    description: inventado\n\n"
                   "  port: false") != 0


def test_lane50_flip_ok_falha():
    assert _mutado(5, TEXTS[5] + '\n&dsi0 { status = "ok"; };\n') != 0


if __name__ == "__main__":
    # Sem pytest no CI: runner script-style (run-lane-tests.sh).
    # Antes rodar direto era vacuo (rc=0 sem executar nenhum teste).
    _fns = [v for k, v in sorted(globals().items())
            if k.startswith("test_") and callable(v)]
    for _fn in _fns:
        _fn()
        print(f"ok {_fn.__name__}")
    print(f"PASS test_panel_o10: {len(_fns)} testes")
