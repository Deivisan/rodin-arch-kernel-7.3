#!/usr/bin/env python3
"""Lane1896: extcon estrangeiro residual fail-closed (NAO-FLASHABLE).

Rodin nao tem no/provider extcon (DTS usb/board: 0 extcon/ptn5150/
cros-ec/usb-gpio/connector; USB disabled, sem role-switch provider),
mas defconfig+seed ligavam PTN5150=m (CC I2C NXP), USB_GPIO=y
(VBUS/ID por GPIO) e USBC_CROS_EC=y (EC ChromeOS inexistente), sem
pin no fragmento usb, sem espelho no checker e com o checker orfao
(mini-build so chamava o de audio). O loop de sobrevivencia do
mini-build forcava os =m/=y a sobreviver ao Kconfig; pin off faz o
mesmo loop reprovar default/select que religue no .config.

Substring: CONFIG_EXTCON_USB e prefixo de EXTCON_USB_GPIO e de
EXTCON_USBC_CROS_EC, e CONFIG_EXTCON (classe) e substring de todos;
grep ingenuo confunde. Aqui tudo e ancorado exato (fullmatch).
Classe EXTCON sozinha e inerte (select alheio pode liga-la) e nao e
pinada; provider EXTCON_* ligado, qualquer um, reprova.
"""
import pathlib
import re
import unittest

FOREIGN = ("EXTCON_PTN5150", "EXTCON_USB_GPIO", "EXTCON_USBC_CROS_EC")
FAMILY = re.compile(r"CONFIG_EXTCON_\w+")


def errors(text, require_pins=True):
    """Erros fail-closed num texto de config (ancorado exato)."""
    out, seen, errs = {}, {}, []
    for raw in text.splitlines():
        line = raw.strip()
        m = re.fullmatch(r"(CONFIG_\w+)=(\S+)", line)
        if m:
            sym, val = m.group(1), m.group(2)
        else:
            m = re.fullmatch(r"# (CONFIG_\w+) is not set", line)
            if not m:
                continue
            sym, val = m.group(1), None
        if sym in seen and (FAMILY.fullmatch(sym)
                            or sym == "CONFIG_EXTCON"):
            errs.append(f"duplicado last-wins: {sym}")
        seen[sym] = val
        out[sym] = val
    for sym, val in out.items():
        if FAMILY.fullmatch(sym) and val is not None:
            errs.append(f"{sym}={val}: provider extcon estrangeiro "
                        "sem no/provider, must stay off")
    if require_pins:
        for name in FOREIGN:
            sym = f"CONFIG_{name}"
            if sym not in out:
                errs.append(f"{sym} ausente: pin off exigido "
                            "(default/select/seed religaria)")
            elif out[sym] is not None:
                errs.append(f"{sym}={out[sym]}: want off")
    return errs


PINS = "".join(f"# CONFIG_{s} is not set\n" for s in FOREIGN)


class TestExtconExt(unittest.TestCase):
    def test_pins_ok_e_classe_inerte(self):
        self.assertEqual(errors(PINS), [])
        # classe sozinha (select alheio) nao reprova; provider sim
        self.assertEqual(errors(PINS + "CONFIG_EXTCON=y\n"), [])
        self.assertTrue(errors(PINS + "CONFIG_EXTCON_GPIO=y\n"))

    def test_negativos(self):
        casos = {
            "religar_m": PINS.replace(
                "# CONFIG_EXTCON_PTN5150 is not set",
                "CONFIG_EXTCON_PTN5150=m"),
            "religar_y": PINS.replace(
                "# CONFIG_EXTCON_USB_GPIO is not set",
                "CONFIG_EXTCON_USB_GPIO=y"),
            "pin_apagado": PINS.replace(
                "# CONFIG_EXTCON_USBC_CROS_EC is not set\n", ""),
            "dup_last_wins": PINS + "CONFIG_EXTCON_USB_GPIO=y\n",
            # substring: pin USBC duplicado no lugar do USB_GPIO;
            # grep CONFIG_EXTCON_USB passaria, ancorado reprova
            "substring_usb": PINS.replace(
                "# CONFIG_EXTCON_USB_GPIO is not set",
                "# CONFIG_EXTCON_USBC_CROS_EC is not set"),
            # pin da classe no lugar do provider
            "classe_no_lugar": PINS.replace(
                "# CONFIG_EXTCON_PTN5150 is not set",
                "# CONFIG_EXTCON is not set"),
            "sufixo_comentario": PINS.replace(
                "# CONFIG_EXTCON_PTN5150 is not set",
                "# CONFIG_EXTCON_PTN5150 is not set # off"),
            "igual_n": PINS.replace(
                "# CONFIG_EXTCON_PTN5150 is not set",
                "CONFIG_EXTCON_PTN5150=n"),
            "familia_nova": PINS + "CONFIG_EXTCON_MAX77693=m\n",
            "espacos": PINS.replace(
                "# CONFIG_EXTCON_USB_GPIO is not set",
                "#  CONFIG_EXTCON_USB_GPIO  is not set"),
        }
        for nome, texto in casos.items():
            with self.subTest(caso=nome):
                self.assertTrue(errors(texto), nome)

    def test_espelhos_e_checker_ligado(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        cfg = root / "arch/arm64/configs"
        if not cfg.is_dir():
            return  # staging standalone; prova externa cobre
        for nome in ("rodin_defconfig", "seed-off.config",
                     "rodin-73-usb.config"):
            texto = (cfg / nome).read_text()
            self.assertEqual(errors(texto), [], nome)
        checker = (root / "scripts/check-rodin-usb-disabled.py"
                   ).read_text()
        for name in FOREIGN:
            self.assertIn(f'"CONFIG_{name}": None', checker)
        self.assertIn("EXTCON_SYM", checker)
        mini = (root / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-usb-disabled.py", mini)


if __name__ == "__main__":
    unittest.main()
