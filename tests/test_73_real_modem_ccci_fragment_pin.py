#!/usr/bin/env python3
"""Noite-0400 lane08 modem-ccci: pin fragmento x resto.

O simbolo local MTK_CCCI_MT6899 so pode existir atribuido no
fragmento rodin-73-modem-ccci-skeleton.config (off exato).
Antes desta regra nenhum checker lia os demais
arch/arm64/configs/*.config: um CONFIG_MTK_CCCI_MT6899=y num
fragmento vizinho passava em tudo e o merge_config ligaria o
esqueleto CCCI sem provider medido nem OK do Deivison (modem
falha ate no 6.6.166: CCCI read fail, md_state=0). No
defconfig/seed o pin tambem e proibido (regen 088b456: simbolo
local fora do fragmento quebra o roundtrip).

NAO-FLASHABLE, HW=0: offline, nao autoriza boot/flash/UFS.
Sem skip: arquivo ausente e falha.
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_ccci_skeleton",
    ROOT / "scripts" / "check-rodin-modem-ccci-skeleton.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)

FRAGMENT = checker.PATHS["fragment"]
DEFCONFIG = checker.PATHS["defconfig"]
SEED = checker.PATHS["seed"]
NEIGHBOUR = "arch/arm64/configs/rodin-73-modem-failclosed.config"


def real_configs():
    """Todos os configs reais exceto o fragmento skeleton."""
    cfg_dir = ROOT / checker.CONFIGS_DIR
    out = {}
    for p in sorted(cfg_dir.glob("*.config")):
        rel = f"{checker.CONFIGS_DIR}/{p.name}"
        if rel != FRAGMENT:
            out[rel] = p.read_text()
    out[DEFCONFIG] = (ROOT / DEFCONFIG).read_text()
    return out


class TestCcciFragmentPin(unittest.TestCase):
    def test_real_tree_symbol_only_in_fragment(self):
        configs = real_configs()
        # O scan tem de cobrir defconfig, seed e vizinhos de
        # verdade, nao um conjunto vazio que passa vacuamente.
        self.assertIn(DEFCONFIG, configs)
        self.assertIn(SEED, configs)
        self.assertIn(NEIGHBOUR, configs)
        self.assertGreaterEqual(len(configs), 3)
        self.assertEqual(checker.audit_config_scan(configs), [])
        frag = (ROOT / FRAGMENT).read_text()
        self.assertIn("# CONFIG_MTK_CCCI_MT6899 is not set", frag)

    def test_mutant_neighbour_fragment_enable_fails(self):
        configs = real_configs()
        configs[NEIGHBOUR] += "CONFIG_MTK_CCCI_MT6899=y\n"
        err = checker.audit_config_scan(configs)
        self.assertTrue(any(NEIGHBOUR in e for e in err), err)

    def test_mutant_neighbour_fragment_module_fails(self):
        err = checker.audit_config_scan(
            {NEIGHBOUR: "CONFIG_MTK_CCCI_MT6899=m\n"})
        self.assertTrue(err)

    def test_mutant_defconfig_off_pin_fails(self):
        # Mesmo off, no defconfig quebra o regen (088b456).
        err = checker.audit_config_scan(
            {DEFCONFIG: "# CONFIG_MTK_CCCI_MT6899 is not set\n"})
        self.assertTrue(any(DEFCONFIG in e for e in err), err)

    def test_mutant_seed_enable_trailing_comment_fails(self):
        # Forma evasiva: comentario a direita escapava do $
        # do MODEM_FAMILY dos espelhos.
        err = checker.audit_config_scan(
            {SEED: "CONFIG_MTK_CCCI_MT6899=y # liga o modem\n"})
        self.assertTrue(any(SEED in e for e in err), err)

    def test_mutant_leading_space_enable_fails(self):
        err = checker.audit_config_scan(
            {NEIGHBOUR: "  CONFIG_MTK_CCCI_MT6899=y\n"})
        self.assertTrue(err)

    def test_prose_mention_is_not_assignment(self):
        err = checker.audit_config_scan(
            {NEIGHBOUR: "# MTK_CCCI_MT6899 fica off no skeleton\n"
                        "# CONFIG_MTK_CCCI_MT6899 so no fragmento\n"})
        self.assertEqual(err, [])


if __name__ == "__main__":
    unittest.main()
