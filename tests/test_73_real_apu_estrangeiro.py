"""APU/NPU estrangeiro residual fail-closed (NAO-FLASHABLE, HW=0).

Regressao: CONFIG_RPMSG_QCOM_GLINK_RPM=y + CONFIG_RPMSG_VIRTIO=y
selecionavam RPMSG invisivel (sem linha CONFIG_RPMSG) e armavam
CONFIG_CROS_EC_RPMSG=m, sem pin de DRM_ACCEL/Ethos-U/Rocket/QAIC;
o checker APU passava e o mini-build nem o chamava.

Lane caca3-8 (checker sem teste negativo): ate aqui o teste so
cobria o caminho PASS (pins na arvore real + checker rc=0), logo
um checker quebrado-sempre-verde (ex.: esvaziado) passava no CI.
Os mutantes abaixo montam uma arvore sintetica minima que o
checker aprova e exigem rc=1 nomeando o furo em cada mutacao.
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
OFF = ["CONFIG_MTK_APUSYS_SUPPORT", "CONFIG_MTK_APUSYS_MDLA_SUPPORT",
       "CONFIG_MTK_APUSYS_VPU", "CONFIG_REMOTEPROC", "CONFIG_DRM_ACCEL",
       "CONFIG_DRM_ACCEL_ARM_ETHOSU", "CONFIG_DRM_ACCEL_QAIC",
       "CONFIG_DRM_ACCEL_ROCKET", "CONFIG_RPMSG", "CONFIG_RPMSG_QCOM_GLINK",
       "CONFIG_RPMSG_QCOM_GLINK_RPM", "CONFIG_RPMSG_VIRTIO",
       "CONFIG_CROS_EC_RPMSG"]
CHECKER = ROOT / "scripts/check-rodin-apu-iommu-power.py"
# label -> (fragmento definidor, nome plain do no no DTS real).
# O nome plain importa: o checker conta headers por nome e exige
# exatamente 1 por no (redefinicao plana mergeia no dtc); fixture
# generica nao tinha nenhum dos 10 headers e o sintetico limpo
# reprovava (regressao ci-testes-b @7d6d88c).
NODES = {
    "apusys_rv": ("mt6899-apu.dtsi", "apusys-rv@190e1000"),
    "apusys_hw_logger": ("mt6899-apu.dtsi", "apusys-hw-logger@19024000"),
    "apu_top_3": ("mt6899-apu.dtsi", "apu-top-3@1c000000"),
    "apu_iommu0": ("mt6899-iommu-smi.dtsi", "iommu@19010000"),
    "apu_iommu1": ("mt6899-iommu-smi.dtsi", "iommu@19015000"),
    "apusys_apummu": ("mt6899-apu-root.dtsi", "apusys-apummu"),
    "mtk_apu_mem_data": ("mt6899-apu-root.dtsi", "mtk-apu-mem-data"),
    "mtk_apu_mem_code": ("mt6899-apu-root.dtsi", "mtk-apu-mem-code"),
    "mdla": ("mt6899-apu-root.dtsi", "mdla"),
    "mvpu": ("mt6899-apu-root.dtsi", "mvpu"),
}


def build_tree(root):
    """Arvore sintetica minima que o checker aprova (base limpa)."""
    dts = root / "arch/arm64/boot/dts/mediatek"
    cfg = root / "arch/arm64/configs"
    dts.mkdir(parents=True)
    cfg.mkdir(parents=True)
    frags = {}
    for label, (frag, name) in NODES.items():
        frags.setdefault(frag, []).append(
            f'\t{label}: {name} {{\n\t\tstatus = "disabled";\n\t}};')
    for frag, nodes in frags.items():
        (dts / frag).write_text("/ {\n" + "\n".join(nodes) + "\n};\n")
    (dts / "mt6899-rodin.dts").write_text("".join(
        f'&{label} {{\n\tstatus = "disabled";\n}};\n' for label in NODES))
    (dts / "mt6899.dtsi").write_text("/* sintetico */\n")
    pins = "".join(f"# {sym} is not set\n" for sym in OFF)
    (cfg / "rodin-73-apu.config").write_text(pins)
    (cfg / "rodin_defconfig").write_text(pins)
    return dts, cfg


def run_checker(root):
    return subprocess.run([sys.executable, str(CHECKER), str(root)],
                          capture_output=True, text=True, timeout=60)


class TestApuEstrangeiro(unittest.TestCase):
    def test_pins_espelhados_ancorados(self):
        for rel in ("arch/arm64/configs/rodin_defconfig",
                    "arch/arm64/configs/rodin-73-apu.config"):
            text = (ROOT / rel).read_text()
            for sym in OFF:
                self.assertRegex(text, rf"(?m)^# {sym} is not set$", rel)
                self.assertNotRegex(text, rf"(?m)^{sym}=[ym]$", rel)

    def test_checker_chamado_no_mini_build_e_passa(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-apu-iommu-power.py", mini)
        r = subprocess.run(
            [sys.executable,
             str(ROOT / "scripts/check-rodin-apu-iommu-power.py"), str(ROOT)],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def assert_mutant_fails(self, mutate, needle):
        with tempfile.TemporaryDirectory(prefix="apu-mutant-") as td:
            root = pathlib.Path(td)
            dts, cfg = build_tree(root)
            mutate(dts, cfg)
            r = run_checker(root)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn(needle, r.stdout)

    def test_sintetico_limpo_passa(self):
        with tempfile.TemporaryDirectory(prefix="apu-limpo-") as td:
            root = pathlib.Path(td)
            build_tree(root)
            r = run_checker(root)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("PASS:", r.stdout)

    def test_mutante_status_okay_no_fragmento_falha(self):
        def mut(dts, cfg):
            p = dts / "mt6899-apu.dtsi"
            p.write_text(p.read_text().replace(
                'apusys_rv: apusys-rv@190e1000 {\n\t\tstatus = "disabled";',
                'apusys_rv: apusys-rv@190e1000 {\n\t\tstatus = "okay";', 1))
        self.assert_mutant_fails(mut, "apusys_rv: status='okay'")

    def test_mutante_override_okay_na_placa_falha(self):
        def mut(dts, cfg):
            p = dts / "mt6899-rodin.dts"
            p.write_text(p.read_text().replace(
                '&mdla {\n\tstatus = "disabled";',
                '&mdla {\n\tstatus = "okay";', 1))
        self.assert_mutant_fails(mut, "&mdla: override in mt6899-rodin.dts status='okay', want disabled")

    def test_mutante_override_ausente_falha(self):
        def mut(dts, cfg):
            p = dts / "mt6899-rodin.dts"
            p.write_text(p.read_text().replace(
                '&mvpu {\n\tstatus = "disabled";\n};\n', ""))
        self.assert_mutant_fails(mut, "&mvpu: no override")

    def test_mutante_power_domains_no_escopo_apu_falha(self):
        def mut(dts, cfg):
            p = dts / "mt6899-apu-root.dtsi"
            p.write_text(p.read_text().replace(
                'mdla: mdla {\n\t\tstatus = "disabled";',
                'mdla: mdla {\n\t\tpower-domains = <&pd 0>;\n'
                '\t\tstatus = "disabled";', 1))
        self.assert_mutant_fails(mut, "forbidden property")

    def test_mutante_config_ligado_falha(self):
        def mut(dts, cfg):
            p = cfg / "rodin_defconfig"
            p.write_text(p.read_text().replace(
                "# CONFIG_DRM_ACCEL is not set", "CONFIG_DRM_ACCEL=y"))
        self.assert_mutant_fails(
            mut, "CONFIG_DRM_ACCEL enabled in rodin_defconfig")

    def test_mutante_pin_removido_do_fragmento_falha(self):
        def mut(dts, cfg):
            p = cfg / "rodin-73-apu.config"
            p.write_text(p.read_text().replace(
                "# CONFIG_RPMSG is not set\n", ""))
        self.assert_mutant_fails(
            mut, "CONFIG_RPMSG: not pinned off in rodin-73-apu.config")

    # Lane reposicao-1742/03: furos provados rc=0 no checker da main
    # (override fora do escopo proibido, status duplicado/filho,
    # segundo override, override no .dtsi, =y apos pin no fragmento).
    def test_mutante_power_no_override_da_placa_falha(self):
        def mut(dts, cfg):
            p = dts / "mt6899-rodin.dts"
            p.write_text(p.read_text().replace(
                '&mdla {\n\tstatus = "disabled";',
                '&mdla {\n\tpower-domains = <&pd 0>;\n'
                '\tfirmware-name = "apu.bin";\n\tstatus = "disabled";', 1))
        self.assert_mutant_fails(mut, "forbidden property")

    def test_mutante_status_duplicado_no_fragmento_falha(self):
        def mut(dts, cfg):
            p = dts / "mt6899-apu-root.dtsi"
            p.write_text(p.read_text().replace(
                'mdla: mdla {\n\t\tstatus = "disabled";',
                'mdla: mdla {\n\t\tstatus = "disabled";\n'
                '\t\tstatus = "okay";', 1))
        self.assert_mutant_fails(mut, "mdla: status='okay'")

    def test_mutante_status_duplicado_no_override_falha(self):
        def mut(dts, cfg):
            p = dts / "mt6899-rodin.dts"
            p.write_text(p.read_text().replace(
                '&mvpu {\n\tstatus = "disabled";',
                '&mvpu {\n\tstatus = "disabled";\n\tstatus = "okay";', 1))
        self.assert_mutant_fails(mut, "&mvpu: override in mt6899-rodin.dts status='okay', want disabled")

    def test_mutante_filho_okay_no_apusys_rv_falha(self):
        def mut(dts, cfg):
            p = dts / "mt6899-apu.dtsi"
            p.write_text(p.read_text().replace(
                'apusys_rv: apusys-rv@190e1000 {\n\t\tstatus = "disabled";',
                'apusys_rv: apusys-rv@190e1000 {\n\t\tstatus = "disabled";\n'
                '\t\tchannel@0 { status = "okay"; };', 1))
        self.assert_mutant_fails(mut, "apusys_rv: status='okay'")

    def test_mutante_segundo_override_okay_falha(self):
        def mut(dts, cfg):
            p = dts / "mt6899-rodin.dts"
            p.write_text(p.read_text() + '&mdla {\n\tstatus = "okay";\n};\n')
        self.assert_mutant_fails(mut, "&mdla: override in mt6899-rodin.dts status='okay', want disabled")

    def test_mutante_override_okay_no_dtsi_falha(self):
        def mut(dts, cfg):
            (dts / "mt6899.dtsi").write_text(
                '&mdla {\n\tstatus = "okay";\n};\n')
        self.assert_mutant_fails(mut, "&mdla: override in mt6899.dtsi status='okay', want disabled")

    def test_mutante_config_ligado_apos_pin_no_fragmento_falha(self):
        def mut(dts, cfg):
            p = cfg / "rodin-73-apu.config"
            p.write_text(p.read_text() + "CONFIG_MTK_APUSYS_SUPPORT=y\n")
        self.assert_mutant_fails(
            mut, "CONFIG_MTK_APUSYS_SUPPORT enabled in rodin-73-apu.config")

    def test_mutante_redefinicao_plana_falha(self):
        def mut(dts, cfg):
            (dts / "mt6899.dtsi").write_text(
                '/ { mdla { status = "okay"; }; };\n')
        self.assert_mutant_fails(mut, "mdla: 2 node headers")

    def test_mutante_orfao_reaparece_falha(self):
        def mut(dts, cfg):
            (dts / "mt6899-apu-iommu-power.dtsi").write_text("/* orfao */\n")
        self.assert_mutant_fails(mut, "orphan mt6899-apu-iommu-power.dtsi")


if __name__ == "__main__":
    unittest.main()
