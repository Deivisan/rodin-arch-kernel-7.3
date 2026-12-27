"""LVTS: todo gate do probe e imposto, nenhum e so log.

NAO-FLASHABLE, HW=0. O probe calculava efuse_gate
(presenca/nomes lvts_e_data1..9), calib_gate e provider_gate,
mas so calib/provider tinham `if (gate) return -ENODEV;`:
efuse_gate ia so para o dev_err. Hoje probe_guard recusa
sempre, mas no dia em que calib/provider ganharem caminho de
sucesso revisado, uma descricao efuse parcial/reordenada
(-ENODATA/-EINVAL) passaria sem recusar. Pin exato dos tres
returns no driver + espelho no checker sem-flip; remover
qualquer um reprova. Nome casa o glob test_73_real_* do CI.
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATES = ("efuse_gate", "calib_gate", "provider_gate")


def pins_ok(lvts, checker):
    for gate in GATES:
        if lvts.count(f"if ({gate})\n\t\treturn -ENODEV;") != 1:
            return False
        if f'"{gate}"' not in checker:
            return False
    return "nao imposto no probe" in checker


class TestEfuseGateEnforced(unittest.TestCase):
    def test_pins_reais(self):
        lvts = (ROOT / "drivers/thermal/mt6899-lvts.c").read_text()
        checker = (ROOT / "scripts/check-rodin-sensores-termica"
                   "-charger-sem-flip.py").read_text()
        self.assertTrue(pins_ok(lvts, checker))

    def test_mutantes(self):
        lvts = "\n".join(f"if ({g})\n\t\treturn -ENODEV;"
                         for g in GATES)
        checker = ('"efuse_gate" "calib_gate" "provider_gate" '
                   "nao imposto no probe")
        self.assertTrue(pins_ok(lvts, checker))
        for gate in GATES:  # gate vira so log (o furo do efuse)
            mut = lvts.replace(f"if ({gate})\n\t\treturn -ENODEV;",
                               f"dev_err(dev, \"%d\", {gate});")
            self.assertFalse(pins_ok(mut, checker), gate)
        # espelho do checker removido tambem reprova
        self.assertFalse(pins_ok(lvts, checker.replace(
            '"efuse_gate"', '"outro_gate"')))


if __name__ == "__main__":
    unittest.main()
