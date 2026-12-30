"""Testes do checker unico G0-G5 (ENABLE_ALLOWED=0, NAO-FLASHABLE, HW=0).

Fixture = arvore sintetica minima que satisfaz os invariantes; cada
negativo muta UM ponto e exige reprova fail-closed. Nenhum teste
flasheia/reboota/toca UFS: so arquivos temporarios e o checker.
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-gates-g0-g5.py"
_spec = importlib.util.spec_from_file_location("gates_g0_g5", CHECKER)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

DTS = "arch/arm64/boot/dts/mediatek"
BOARD_LABELS = mod.G2_LABELS + mod.G3_LABELS


def build_tree(base: Path) -> Path:
    def put(rel: str, text: str) -> None:
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    put("AGENTS.md", "# AGENTS\nNAO-FLASHABLE, HW=0, gates G0-G5.\n")
    put("docs/roadmap.md",
        "# Roadmap\n**HW 0/190, NAO-FLASHABLE.**\n"
        "| Gate | Criterio | Estado |\n|---|---|---|\n"
        "| G0 inventario | x | parcial |\n"
        "| G1 DT | x | em curso |\n"
        "| G2 clocks/power/IOMMU | x | aberto |\n"
        "| G3 drivers/firmware | x | aberto |\n"
        "| G4 userspace/termica/OPP | x | aberto |\n"
        "| G5 flash | OK do Deivison | BLOQUEADO |\n")
    labels = "".join(f'&{lb} {{\n\tstatus = "disabled";\n}};\n'
                     for lb in BOARD_LABELS)
    # 380 filler + 22 labels + 6 opp = 408 = DISABLED_FLOOR (ratchet F2/L1).
    filler = "".join(f'\tn{i} {{\n\t\tstatus = "disabled";\n\t}};\n'
                     for i in range(380))
    put(f"{DTS}/mt6899-rodin.dts",
        "/* NAO-FLASHABLE: gates G0-G5 abertos. */\n/dts-v1/;\n/ {\n"
        '\tcompatible = "xiaomi,rodin", "mediatek,mt6899";\n'
        f"\tsoc {{\n{filler}\t}};\n}};\n"
        '&uart0 {\n\tstatus = "okay";\n};\n' + labels)
    put(f"{DTS}/mt6899-opp-cpufreq.dtsi",
        "".join(f'\topp{i} {{\n\t\tstatus = "disabled";\n\t}};\n'
                for i in range(6)))
    # Infra da STATUS_ABSENT_ALLOWLIST (F2): compatible sem status
    # legitimo -- raiz SoC, CPUs, idle-states, PSCI, GIC, timer,
    # fixed-clocks, soc/odm simple-bus. Sem eles a allowlist fica
    # obsoleta e o checker reprova a fixture (de proposito).
    cpus = "".join(f'\t\tcpu@{n:x} {{\n\t\t\tcompatible = "arm,armv8";\n'
                   f'\t\t}};\n' for n in range(0, 0x800, 0x100))
    put(f"{DTS}/mt6899.dtsi",
        '/ {\n\tcompatible = "mediatek,mt6899";\n'
        f"\tcpus {{\n{cpus}"
        '\t\tidle-states {\n'
        '\t\t\tcompatible = "mediatek,mt6899-idle-states";\n\t\t};\n\t};\n'
        '\tpsci {\n\t\tcompatible = "arm,psci-1.0";\n\t};\n'
        '\tinterrupt-controller@c400000 {\n'
        '\t\tcompatible = "arm,gic-v3";\n\t};\n'
        '\ttimer {\n\t\tcompatible = "arm,armv8-timer";\n\t};\n'
        '\tclk26m {\n\t\tcompatible = "fixed-clock";\n\t};\n'
        '\tclk13m {\n\t\tcompatible = "fixed-clock";\n\t};\n'
        '\tulposc {\n\t\tcompatible = "fixed-clock";\n\t};\n'
        '\tsoc {\n\t\tcompatible = "simple-bus";\n\t};\n};\n')
    put(f"{DTS}/mt6899-fingerprint.dtsi",
        '/ {\n\todm {\n\t\tcompatible = "simple-bus";\n\t};\n};\n')
    put("arch/arm64/configs/rodin_defconfig",
        'CONFIG_LOCALVERSION="-rodin-7.3-nao-flashable"\nCONFIG_PM=y\n')
    put("drivers/pmdomain/mediatek/mt6899-pm-domains.h",
        "#define MT6899_SCPSYS_ENABLE_ALLOWED\t0\n")
    put("drivers/clk/mediatek/clk-mt6899.c", "/* skeleton */\nint x;\n")
    # sound/ e fonte compilavel fora de drivers/ e entra no scan G2
    # (lote 0397); sem o diretorio na fixture o checker reprova
    # fail-closed com "G2: diretorio ausente: sound".
    put("sound/soc/mediatek/mt6899/mt6899-afe.c",
        "/* skeleton */\nint afe;\n")
    put("include/dt-bindings/clock/mt6899-clk.h", "#define CLK_X 1\n")
    put("scripts/qemu-smoke-rodin.sh", "#!/bin/sh\n# smoke\ntrue\n")
    return base


class GatesG0G5Test(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = build_tree(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def check(self, environ=None):
        return mod.check(self.root, environ={} if environ is None else environ)

    def mutate(self, rel: str, old: str, new: str) -> None:
        p = self.root / rel
        text = p.read_text(encoding="utf-8")
        self.assertIn(old, text, rel)
        p.write_text(text.replace(old, new, 1), encoding="utf-8")

    def assertFails(self, needle: str = ""):
        _, errors = self.check()
        self.assertTrue(errors, "deveria reprovar fail-closed")
        if needle:
            self.assertTrue(any(needle in e for e in errors), errors)

    # --- caminho feliz: bloqueado, nunca autorizado -------------------
    def test_arvore_valida_bloqueada(self):
        report, errors = self.check()
        self.assertEqual(errors, [])
        self.assertEqual(report["verdict"], "BLOQUEADO-NAO-FLASHABLE")
        self.assertEqual(report["enable_allowed"], 0)
        self.assertEqual(report["hw"], 0)
        self.assertIs(report["flashable"], False)
        self.assertIs(report["authorizes"], False)
        self.assertEqual(report["gates_cumpridos"], [])
        self.assertEqual(report["gates"]["G5"], "BLOQUEADO")
        self.assertEqual(report["counts"]["okay"], 1)

    def test_okay_so_em_comentario_nao_conta(self):
        self.mutate(f"{DTS}/mt6899-rodin.dts", "gates G0-G5 abertos.",
                    'gates G0-G5; vendor tinha status = "okay" no RTC.')
        self.assertEqual(self.check()[1], [])

    def test_constantes_travadas(self):
        self.assertEqual((mod.ENABLE_ALLOWED, mod.HW), (0, 0))

    # --- G2: ENABLE_ALLOWED=0 -----------------------------------------
    def test_define_enable_1_reprova(self):
        self.mutate("drivers/pmdomain/mediatek/mt6899-pm-domains.h",
                    "ENABLE_ALLOWED\t0", "ENABLE_ALLOWED\t1")
        self.assertFails("G2:")

    def test_define_enable_hex_e_parenteses_reprovam(self):
        for val in ("0x1", "(1)", "(0)", "true"):
            with self.subTest(val=val):
                self.tearDown(); self.setUp()
                self.mutate("drivers/pmdomain/mediatek/mt6899-pm-domains.h",
                            "ENABLE_ALLOWED\t0", f"ENABLE_ALLOWED\t{val}")
                self.assertFails("G2:")

    def test_define_enable_1_em_sound_reprova(self):
        p = self.root / "sound/soc/mediatek/mt6899/mt6899-afe.c"
        p.write_text(p.read_text() + "#define AFE_ENABLE_ALLOWED 1\n")
        self.assertFails("G2:")

    def test_define_removido_reprova(self):
        self.mutate("drivers/pmdomain/mediatek/mt6899-pm-domains.h",
                    "#define MT6899_SCPSYS_ENABLE_ALLOWED\t0\n", "")
        self.assertFails("nenhum *_ENABLE_ALLOWED")

    def test_segundo_define_1_em_outro_header_reprova(self):
        p = self.root / "include/dt-bindings/clock/mt6899-clk.h"
        p.write_text(p.read_text() + "#define RODIN_ENABLE_ALLOWED 1\n")
        self.assertFails("G2:")

    def test_undef_enable_reprova(self):
        p = self.root / "drivers/clk/mediatek/clk-mt6899.c"
        p.write_text("#undef MT6899_SCPSYS_ENABLE_ALLOWED\n")
        self.assertFails("#undef")

    def test_config_enable_allowed_y_reprova(self):
        p = self.root / "arch/arm64/configs/rodin_defconfig"
        p.write_text(p.read_text() + "CONFIG_RODIN_ENABLE_ALLOWED=y\n")
        self.assertFails("G2:")

    def test_env_enable_reprova(self):
        for env in ({"ENABLE_ALLOWED": "1"},
                    {"RODIN_ENABLE_ALLOWED": "true"},
                    {"ENABLE_ALLOWED": ""}):
            with self.subTest(env=env):
                _, errors = self.check(environ=env)
                self.assertTrue(any(e.startswith("G5:") for e in errors))
        self.assertEqual(self.check(environ={"ENABLE_ALLOWED": "0"})[1], [])

    # --- G1: DT ---------------------------------------------------------
    def test_segundo_okay_gpu_reprova(self):
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '&gpu {\n\tstatus = "disabled";',
                    '&gpu {\n\tstatus = "okay";')
        self.assertFails("G1:")

    def test_okay_quebrado_em_linhas_reprova(self):
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '&ufshci {\n\tstatus = "disabled";',
                    '&ufshci {\n\tstatus =\n\t\t"okay";')
        self.assertFails("G1:")

    def test_uart0_desligado_reprova(self):
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '&uart0 {\n\tstatus = "okay";',
                    '&uart0 {\n\tstatus = "disabled";')
        self.assertFails("G1:")

    def test_status_ok_e_enabled_reprovam(self):
        for val in ("ok", "enabled", "OKAY"):
            with self.subTest(val=val):
                self.tearDown(); self.setUp()
                self.mutate(f"{DTS}/mt6899-rodin.dts",
                            '&gpu {\n\tstatus = "disabled";',
                            f'&gpu {{\n\tstatus = "{val}";')
                self.assertFails("G1:")

    def test_status_caixa_trocada_reprova(self):
        # Caca4/05-case: "Status" e propriedade desconhecida p/ OF --
        # no sem compatible fica habilitado (ausencia de status) e o
        # STATUS_RE nao conta. Com folga no piso (aqui +1 disabled
        # extra), o flip passava rc=0; a guarda de caixa reprova.
        p = self.root / f"{DTS}/mt6899-rodin.dts"
        p.write_text(p.read_text()
                     + '&extra {\n\tstatus = "disabled";\n};\n')
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '\tn0 {\n\t\tstatus = "disabled";',
                    '\tn0 {\n\t\tStatus = "disabled";')
        self.assertFails("caixa trocada")

    def test_compatible_caixa_trocada_reprova(self):
        self.mutate(f"{DTS}/mt6899.dtsi",
                    '\tpsci {\n\t\tcompatible = "arm,psci-1.0";',
                    '\tpsci {\n\t\tCompatible = "arm,psci-1.0";')
        self.assertFails("caixa trocada")

    def test_delete_property_reprova(self):
        p = self.root / f"{DTS}/mt6899-rodin.dts"
        p.write_text(p.read_text() + "&gpu {\n\t/delete-property/ status;\n};\n")
        self.assertFails("/delete-")

    def test_dt_amputado_reprova(self):
        p = self.root / f"{DTS}/mt6899-rodin.dts"
        text = p.read_text()
        p.write_text(text[:text.index("\tsoc {")] + "};\n"
                     + text[text.index("&uart0"):])
        self.assertFails("amputado")

    # --- G1: overlay .dtso / DTS fora de mediatek / status em lista ---
    # Furos F1+F3 (reauditoria 0556): o scan era so mediatek/*.dts(i) e
    # STATUS_RE exigia ';' logo apos a string, entao overlay com okay e
    # status = "okay", "disabled"; passavam invisiveis (rc=0 indevido).
    def _put(self, rel: str, text: str) -> None:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def test_overlay_dtso_okay_reprova(self):
        self._put(f"{DTS}/mt6899-rodin-overlay.dtso",
                  '/dts-v1/;\n/plugin/;\n&gpu {\n\tstatus = "okay";\n};\n')
        self.assertFails("G1:")

    def test_overlay_dtso_disabled_passa(self):
        self._put(f"{DTS}/mt6899-rodin-overlay.dtso",
                  '/dts-v1/;\n/plugin/;\n&gpu {\n\tstatus = "disabled";\n};\n')
        self.assertEqual(self.check()[1], [])

    def test_dts_fora_de_mediatek_okay_reprova(self):
        self._put("arch/arm64/boot/dts/outro/mt6899-rodin-extra.dts",
                  '/dts-v1/;\n&gpu {\n\tstatus = "okay";\n};\n')
        self.assertFails("G1:")

    def test_dtso_fora_de_dts_okay_reprova(self):
        self._put("arch/arm64/overlays/rodin.dtso",
                  '/dts-v1/;\n/plugin/;\n&gpu {\n\tstatus = "okay";\n};\n')
        self.assertFails("G1:")

    def test_dts_em_arch_fora_de_boot_dts_okay_reprova(self):
        # F1 residual: scan extra em arch/ era so *.dtso; .dts solto
        # em arch/arm64/ com okay passava rc=0 (mutante noite-0842).
        self._put("arch/arm64/mt6899-rodin-extra.dts",
                  '/dts-v1/;\n&gpu {\n\tstatus = "okay";\n};\n')
        self.assertFails("G1:")

    def test_status_lista_okay_disabled_reprova(self):
        # No filler (sem label G2/G3): OF le a primeira string = okay.
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '\tn0 {\n\t\tstatus = "disabled";',
                    '\tn0 {\n\t\tstatus = "okay", "disabled";')
        self.assertFails("G1:")

    def test_status_lista_disabled_okay_reprova(self):
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '\tn0 {\n\t\tstatus = "disabled";',
                    '\tn0 {\n\t\tstatus = "disabled", "okay";')
        self.assertFails("lista")

    def test_status_lista_label_gpu_reprova(self):
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '&gpu {\n\tstatus = "disabled";',
                    '&gpu {\n\tstatus = "okay", "disabled";')
        self.assertFails("G1:")

    # --- G1/F2: ausencia de status = habilitado (flip por remocao) ----
    CAMERA = (
        "/ {\n\tsoc {\n"
        "\t\tseninf_top: seninf-top@1a300000 {\n"
        '\t\t\tcompatible = "mediatek,seninf-core";\n'
        '\t\t\tstatus = "disabled";\n\n'
        "\t\t\tseninf_csi_0: seninf-csi@11c00000 {\n"
        '\t\t\t\tcompatible = "mediatek,seninf-csi";\n'
        "\t\t\t\treg = <0 0x11c00000 0 0xf00>;\n"
        '\t\t\t\tstatus = "disabled";\n'
        "\t\t\t};\n\t\t};\n\t};\n};\n")

    def test_remover_status_no_nao_listado_reprova(self):
        # seninf_csi_0 real (mt6899-camera.dtsi): fora de G2/G3, sem
        # override no board. Apagar o disabled era flip silencioso;
        # ancestral seninf_top disabled nao excusa (status proprio).
        p = self.root / f"{DTS}/mt6899-camera.dtsi"
        p.write_text(self.CAMERA)
        self.assertEqual(self.check()[1], [])
        p.write_text(self.CAMERA.replace(
            '\t\t\t\treg = <0 0x11c00000 0 0xf00>;\n'
            '\t\t\t\tstatus = "disabled";\n',
            '\t\t\t\treg = <0 0x11c00000 0 0xf00>;\n'))
        self.assertFails("sem status proprio")

    def test_no_novo_compativel_sem_status_reprova(self):
        p = self.root / f"{DTS}/mt6899-extra.dtsi"
        p.write_text('/ {\n\tsoc {\n\t\tfoo@1 {\n'
                     '\t\t\tcompatible = "mediatek,foo";\n'
                     '\t\t};\n\t};\n};\n')
        self.assertFails("sem status proprio")

    def test_remover_disabled_sem_compatible_reprova_no_piso(self):
        # No sem compatible (opp/termica/override): quem pega e o piso
        # ratchet de disabled, nao a regra de compatible.
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '\tn0 {\n\t\tstatus = "disabled";\n\t};\n',
                    '\tn0 {\n\t};\n')
        self.assertFails("disabled=407")

    def test_allowlist_status_ausente_obsoleta_reprova(self):
        self.mutate(f"{DTS}/mt6899.dtsi",
                    '\ttimer {\n\t\tcompatible = "arm,armv8-timer";\n\t};\n',
                    "")
        self.assertFails("obsoleta")

    def test_infra_allowlist_sem_status_passa(self):
        # Fixture ja contem os 19 nos da allowlist; arvore valida e o
        # piso fecha exato (408), sem folga p/ remocao silenciosa.
        report, errors = self.check()
        self.assertEqual(errors, [])
        self.assertEqual(report["counts"]["disabled"],
                         mod.DISABLED_FLOOR)

    # --- G0/G3/G4 -------------------------------------------------------
    def test_roadmap_gate_promovido_reprova(self):
        self.mutate("docs/roadmap.md", "| G5 flash | OK do Deivison | BLOQUEADO |",
                    "| G5 flash | OK do Deivison | PASS |")
        self.assertFails("promovido")

    def test_roadmap_hw_promovido_reprova(self):
        self.mutate("docs/roadmap.md", "HW 0/190", "HW 12/190")
        self.assertFails("G0:")

    def test_agents_sem_marcador_reprova(self):
        self.mutate("AGENTS.md", "NAO-FLASHABLE, HW=0", "flashable, HW=1")
        self.assertFails("G0:")

    def test_compatible_errado_reprova(self):
        self.mutate(f"{DTS}/mt6899-rodin.dts", '"xiaomi,rodin"',
                    '"xiaomi,outro"')
        self.assertFails("compatible")

    def test_label_critico_ausente_reprova(self):
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '&ufshci {\n\tstatus = "disabled";\n};\n', "")
        self.assertFails("G3: &ufshci")

    def test_provider_clock_ausente_reprova(self):
        self.mutate(f"{DTS}/mt6899-rodin.dts",
                    '&topckgen_clk {\n\tstatus = "disabled";\n};\n', "")
        self.assertFails("G2: &topckgen_clk")

    def test_request_firmware_reprova(self):
        p = self.root / "drivers/clk/mediatek/clk-mt6899.c"
        p.write_text("int f(void){ return request_firmware(0,0,0); }\n")
        self.assertFails("request_firmware")

    def test_opp_okay_reprova(self):
        self.mutate(f"{DTS}/mt6899-opp-cpufreq.dtsi",
                    'status = "disabled"', 'status = "okay"')
        self.assertFails("G1:")

    def test_cpufreq_config_y_reprova(self):
        p = self.root / "arch/arm64/configs/rodin-73-opp.config"
        p.write_text("CONFIG_ARM_MEDIATEK_CPUFREQ=y\n")
        self.assertFails("G4:")

    def test_localversion_flashable_reprova(self):
        self.mutate("arch/arm64/configs/rodin_defconfig",
                    "nao-flashable", "flashable")
        self.assertFails("LOCALVERSION")

    # --- G5: flash ------------------------------------------------------
    def test_script_fastboot_reprova(self):
        p = self.root / "scripts/flash.sh"
        p.write_text("#!/bin/sh\nfastboot flash boot boot.img\n")
        self.assertFails("G5:")

    def test_script_dd_block_reprova(self):
        p = self.root / "scripts/qemu-smoke-rodin.sh"
        p.write_text("#!/bin/sh\ndd if=Image of=/dev/block/by-name/boot\n")
        self.assertFails("G5:")

    def test_script_contrabando_acentuado_e_zerowidth_reprova(self):
        p = self.root / "scripts/qemu-smoke-rodin.sh"
        p.write_text("#!/bin/sh\nfástboot\u200b flash boot x\n")
        self.assertFails("G5:")

    def test_flash_token_so_em_comentario_shell_passa(self):
        p = self.root / "scripts/qemu-smoke-rodin.sh"
        p.write_text("#!/bin/sh\n# nunca fastboot aqui\ntrue\n")
        self.assertEqual(self.check()[1], [])

    def test_promocao_authorizes_true_reprova(self):
        p = self.root / "docs/roadmap.md"
        p.write_text(p.read_text() + "\nauthorizes=true\n")
        self.assertFails("G5:")

    def test_symlink_dts_reprova(self):
        target = self.root / f"{DTS}/mt6899-rodin.dts"
        real = self.root / "board-real.dts"
        target.rename(real)
        target.symlink_to(real)
        self.assertFails("symlink")

    def test_fonte_ausente_reprova(self):
        (self.root / "docs/roadmap.md").unlink()
        self.assertFails("G0:")

    # --- CLI ------------------------------------------------------------
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(CHECKER), "--root", str(self.root), *args],
            capture_output=True, text=True, timeout=30)

    def test_cli_ok_json_bloqueado(self):
        r = self.run_cli()
        self.assertEqual(r.returncode, 0, r.stderr)
        doc = json.loads(r.stdout)
        self.assertEqual(doc["enable_allowed"], 0)
        self.assertEqual(doc["verdict"], "BLOQUEADO-NAO-FLASHABLE")

    def test_cli_mutacao_exit2(self):
        self.mutate("drivers/pmdomain/mediatek/mt6899-pm-domains.h",
                    "ENABLE_ALLOWED\t0", "ENABLE_ALLOWED\t1")
        r = self.run_cli()
        self.assertEqual(r.returncode, 2)
        self.assertIn("FAIL G2:", r.stderr)

    def test_cli_sem_flag_enable(self):
        r = self.run_cli("--enable")
        self.assertEqual(r.returncode, 2)
        self.assertIn("unrecognized", r.stderr)

    def test_arvore_real_quando_presente(self):
        # Na arvore integrada valida a fonte real; no staging isolado
        # (so este patch) nao ha fonte e o teste e pulado.
        if not (ROOT / "AGENTS.md").is_file():
            self.skipTest("staging sem arvore real")
        _, errors = mod.check(ROOT, environ={})
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
