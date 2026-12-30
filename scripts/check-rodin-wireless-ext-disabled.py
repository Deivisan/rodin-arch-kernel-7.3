#!/usr/bin/env python3
# Fail closed: WLAN estrangeiro no rodin (MT6899), Linux 7.3.
#
# NAO-FLASHABLE, HW=0.  O unico caminho real de Wi-Fi do POCO X7 Pro
# e o consys MT6899 (nos disabled, sem provider/firmware; dono:
# check-rodin-connsys-disabled.py).  Driver WLAN de outro SoC
# (ath/iwlwifi/brcm/rtw/mt76 PCIe-USB/etc.) nunca pode ligar aqui:
# nao ha hardware, e um flip de CFG80211/WLAN_VENDOR_* traria varios
# por default/select do Kconfig sem ninguem pedir um a um.
#
# Invariantes (cada uma fecha um bypass demonstrado nas lanes
# 1761/1812/1824):
#   - pin explicito off dos 82 simbolos nos 3 espelhos
#     (rodin_defconfig, seed-off.config, rodin-73-connsys.config),
#     linha ancorada exata: pin dentro de comentario maior, com
#     trailing ou espaco inicial NAO conta (anti-substring);
#   - nenhum flip =y/=m por familia ancorada em NENHUM arquivo de
#     arch/arm64/configs/ (fragmento novo tambem), com espacos em
#     volta do "=" e comentario trailing contando como ligado;
#   - familia ancorada nao gera falso positivo nos vizinhos reais
#     do defconfig: USB_RTL8150/8152 (ethernet), MTD_NAND_BRCMNAND,
#     BTRFS_FS, WWAN, ARM_AIROHA_* (AIRO != AIROHA);
#   - flip tambem cobre a pilha generica sem pin nos espelhos
#     (WIRELESS/WIRELESS_EXT/WEXT_*/LIB80211*/NL80211*/WLAN puro) e
#     drivers estrangeiros fora da lista de pins (WILC/IPW/P54/
#     RTL8180/8185/AIRO/HERMES/ATMEL/WL3501...), com espaco inicial
#     e =Y/=M contando como ligado (fail-closed);
#   - varredura recursiva de configs/: fragmento em subdiretorio ou
#     com sufixo .cfg/.fragment/*_defconfig tambem e varrido;
#   - pin duplicado ou espelho ausente = FAIL (nunca skip).
#
# Usage: check-rodin-wireless-ext-disabled.py [tree-root]
# Exit 0 = PASS, 1 = FAIL com motivos.
import pathlib
import re
import sys

CONFIGS_DIR = "arch/arm64/configs"
MIRRORS = [
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "arch/arm64/configs/rodin-73-connsys.config",
]
VENDORS = [
    "WLAN_VENDOR_ADMTEK", "WLAN_VENDOR_ATH", "WLAN_VENDOR_ATMEL",
    "WLAN_VENDOR_BROADCOM", "WLAN_VENDOR_INTEL",
    "WLAN_VENDOR_INTERSIL", "WLAN_VENDOR_MARVELL",
    "WLAN_VENDOR_MEDIATEK", "WLAN_VENDOR_RALINK",
    "WLAN_VENDOR_REALTEK", "WLAN_VENDOR_RSI", "WLAN_VENDOR_ST",
    "WLAN_VENDOR_TI", "WLAN_VENDOR_ZYDAS", "WLAN_VENDOR_QUANTENNA",
    "WLAN_VENDOR_MICROCHIP", "WLAN_VENDOR_MORSEMICRO",
    "WLAN_VENDOR_NXP", "WLAN_VENDOR_PURELIFI", "WLAN_VENDOR_SILABS",
]
# Drivers filhos: sem pin, default/select os liga junto com o vendor.
# MT76/MT79 sao MediaTek PCIe/USB, estrangeiros ao consys MT6899.
FOREIGN = [
    "ATH5K", "ATH9K", "ATH9K_HTC", "ATH10K", "ATH11K", "ATH12K",
    "ATH6KL", "CARL9170", "WIL6210", "IWLWIFI", "B43", "B43LEGACY",
    "BRCMFMAC", "BRCMSMAC", "RTW88", "RTW89", "RTL8187",
    "RTL8192CE", "RTL8192CU", "RTL8192DE", "RTL8192SE", "RTL8723BE",
    "RTL8821AE", "RTL8XXXU", "MT7601U", "MT76x0U", "MT76x2U",
    "MT76x2E", "MT7603E", "MT7615E", "MT7663U", "MT7663S",
    "MT7915E", "MT7921E", "MT7921U", "MT7921S", "MT7925E",
    "MT7925U", "MT7996E", "MWIFIEX", "LIBERTAS", "RT2X00",
    "RT2800USB", "RT2800PCI", "RT73USB", "RT2500USB", "RT61PCI",
    "RT2400PCI", "WL1251", "WL12XX", "WL18XX", "CW1200", "RSI_91X",
    "ZD1211RW", "ADM8211", "AT76C50X_USB", "HOSTAP", "ORINOCO",
    "MAC80211_HWSIM",
]
PINNED = ["CFG80211", "MAC80211", "MAC80211_LEDS"] + VENDORS + FOREIGN
# Familia ancorada: cobre filho futuro (ATH13K, RTW90, MT7997E) sem
# pegar RTL8152/BRCMNAND.  Cauda [A-Za-z0-9_]* cobre MT76x0U.
FLIP_RE = re.compile(
    r"^\s*CONFIG_("
    r"CFG80211(?:_[A-Z0-9]+)*|MAC80211(?:_[A-Z0-9]+)*"
    r"|WIRELESS(?:_EXT)?|WEXT_[A-Z0-9_]+|LIB80211(?:_[A-Z0-9]+)*"
    r"|NL80211[A-Z0-9_]*|IEEE80211[A-Z0-9_]*"
    r"|WLAN_VENDOR_[A-Z0-9_]+|WLAN"
    r"|ATH[A-Z0-9_]*|CARL9170|WIL6210|IWL[A-Z0-9_]*"
    r"|B43[A-Z0-9_]*|BRCM(?:FMAC|SMAC|UTIL)[A-Z0-9_]*"
    r"|RTW[0-9][A-Z0-9_]*"
    r"|RTL8(?:180|185|187|192|723|821|XXX)[A-Z0-9_]*"
    r"|MT7[69][A-Za-z0-9_]*|MWIFIEX[A-Z0-9_]*|LIBERTAS[A-Z0-9_]*"
    r"|RT(?:2X00|2800|73USB|2500|61PCI|2400)[A-Z0-9_]*"
    r"|WL1[28][A-Z0-9_]*|CW1200|RSI_91X|ZD1211[A-Z0-9_]*"
    r"|ADM8211|AT76C50X[A-Z0-9_]*|HOSTAP[A-Z0-9_]*|ORINOCO[A-Z0-9_]*"
    r"|WILC[A-Z0-9_]*|IPW[0-9][A-Z0-9_]*|P54(?:USB|PCI|COMMON)"
    r"|AIRO(?:_CS)?|HERMES|ATMEL|WL3501|WAVELAN|NETWAVE"
    r")\s*=\s*[ymYM](?:\s+#.*)?\s*$")


def check_texts(texts):
    """texts: {relpath: conteudo} de todos os configs.  Puro, sem IO,
    para o teste mutar em memoria."""
    errors = []
    for rel in MIRRORS:
        if rel not in texts:
            errors.append(f"espelho ausente: {rel}")
    for rel, text in sorted(texts.items()):
        for line in text.splitlines():
            m = FLIP_RE.match(line)
            if m:
                errors.append(
                    f"CONFIG_{m.group(1)} ligado em {rel}: {line!r}")
    for rel in MIRRORS:
        if rel not in texts:
            continue
        lines = texts[rel].splitlines()
        for sym in PINNED:
            pin = f"# CONFIG_{sym} is not set"
            n = lines.count(pin)  # linha exata, nunca substring
            if n == 0:
                errors.append(f"CONFIG_{sym} sem pin off em {rel}")
            elif n > 1:
                errors.append(
                    f"CONFIG_{sym} pin duplicado ({n}x) em {rel}")
    return errors


def check(root):
    cfg_dir = root / CONFIGS_DIR
    if not cfg_dir.is_dir():
        return [f"diretorio ausente: {CONFIGS_DIR}"]
    texts = {}
    for cfg in sorted(cfg_dir.rglob("*")):
        if cfg.is_file() and (cfg.suffix in (".config", ".cfg",
                                             ".fragment")
                              or cfg.name.endswith("_defconfig")):
            rel = cfg.relative_to(root).as_posix()
            texts[rel] = cfg.read_text()
    return check_texts(texts)


def main(argv):
    root = (pathlib.Path(argv[1]) if len(argv) > 1
            else pathlib.Path(__file__).resolve().parents[1])
    errors = check(root)
    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        return 1
    print(f"PASS: WLAN estrangeiro off, {len(PINNED)} pins x "
          f"{len(MIRRORS)} espelhos, zero flip em configs "
          f"(NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
