#!/usr/bin/env python3
"""Ethernet/PHY de rede estrangeiros OFF fail-closed (NAO-FLASHABLE, HW=0).

Rodin/MT6899 nao tem MAC ethernet nem PHY de rede (zero no
ethernet/gmac/mdio no DTS). O menu ETHERNET do Kconfig pinado e
"default y" e nem aparecia no defconfig: ligava por default invisivel
e 50 drivers/PHYs estrangeiros iam =m/=y sem checker nenhum.

Exige pin "# CONFIG_X is not set" de linha inteira (ancorado: pin
falso dentro de comentario nao conta) p/ ETHERNET + os 50 simbolos em
rodin_defconfig E seed-off.config, proibe qualquer um ligado em
fragmento rodin-73-*.config e exige a chamada no mini-build.sh
(checker orfao = FAIL): exatamente uma, em top-level executavel
(fora de if/for/while/case/funcao/heredoc, sem exit/set +e/redefinicao
de python3/ROOT antes dela -- presenca morta nao conta).
Duplicado/malformado/ausente = FAIL.
Exit 0=PASS, 1=FAIL, 2=uso/IO.
"""
import argparse
import pathlib
import re
import sys

PINNED_OFF = [
    "ETHERNET", "NET_DSA_BCM_SF2", "ENA_ETHERNET", "AMD_XGBE",
    "ATL1C", "BCMGENET", "BNX2X", "SYSTEMPORT", "MACB",
    "THUNDER_NIC_PF", "HIX5HD2_GMAC", "HNS_DSAF", "HNS_ENET",
    "HNS3", "E1000", "E1000E", "IGB", "IGBVF", "SKY2",
    "NET_VENDOR_MEDIATEK", "NET_MEDIATEK_STAR_EMAC", "MLX4_EN",
    "MLX5_CORE", "MLX5_CORE_EN", "QCOM_EMAC", "R8169", "SMC91X",
    "SMSC911X", "STMMAC_ETH", "DWMAC_MEDIATEK", "XILINX_AXI_EMAC",
    "LED_TRIGGER_PHY", "AQUANTIA_PHY", "BCM54140_PHY",
    "MARVELL_PHY", "MARVELL_10G_PHY", "MARVELL_88Q2XXX_PHY",
    "MICREL_PHY", "MICROSEMI_PHY", "AT803X_PHY", "QCA808X_PHY",
    "ROCKCHIP_PHY", "DP83822_PHY", "DP83867_PHY", "DP83869_PHY",
    "DP83TD510_PHY", "DP83TG720_PHY", "VITESSE_PHY",
    "XILINX_GMII2RGMII", "MDIO_BUS_MUX_MULTIPLEXER",
    "MDIO_BUS_MUX_MMIOREG",
]
WIRING = 'python3 "$ROOT/scripts/check-rodin-ethernet-ext-disabled.py"' \
    ' --root "$ROOT"'


def parse(path):
    """(dict simbolo->valor, erros). Linha inteira ancorada."""
    vals, errs = {}, []
    for i, line in enumerate(path.read_text().splitlines(), 1):
        m = re.match(r"CONFIG_([A-Za-z0-9_]+)=(.*)$", line)
        n = re.match(r"# CONFIG_([A-Za-z0-9_]+) is not set$", line)
        if m:
            sym, val = m.group(1), m.group(2)
        elif n:
            sym, val = n.group(1), "n"
        elif line.startswith("CONFIG_") or line.startswith("# CONFIG_"):
            errs.append(f"{path.name}:{i}: malformada: {line!r}")
            continue
        else:
            continue
        if sym in vals:
            errs.append(f"{path.name}:{i}: duplicado CONFIG_{sym}")
        vals[sym] = val
    return vals, errs


def _strip_shell(line):
    line = re.sub(r"'(?:[^']*)'", "''", line)
    line = re.sub(r'"(?:[^"\\]|\\.)*"', '""', line)
    return line.split("#", 1)[0]


def wiring_errors(text):
    """Chamada viva no mini-build, nao so presente (fail-closed).

    Linha exata dentro de `if false`, funcao nunca chamada ou heredoc,
    apos `exit`/`set +e`, ou com python3/ROOT redefinidos, nunca roda
    (ou roda na arvore errada) mas satisfazia a checagem de presenca.
    """
    lines = text.splitlines()
    hits = [i for i, line in enumerate(lines) if line == WIRING]
    if len(hits) != 1:
        return [f"mini-build.sh: chamada do checker x{len(hits)} "
                "(esperado exatamente 1, orfao/duplicado)"]
    errs, depth, func, heredoc = [], 0, 0, None
    root_assigns, errexit = 0, False
    for i, line in enumerate(lines[:hits[0]], 1):
        if heredoc is not None:
            if line.strip() == heredoc:
                heredoc = None
            continue
        stripped = _strip_shell(line)
        m = re.search(r"(?<!<)<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)",
                      line)
        if m and not line.lstrip().startswith("#"):
            heredoc = m.group(1)
        if re.match(r"\s*(?:function\s+)?python3\s*\(\)", line) or \
                re.match(r"\s*alias\s+python3=", line):
            errs.append(f"mini-build.sh:{i}: python3 redefinido "
                        "antes da chamada")
        if re.match(r"(?:export\s+|readonly\s+)?ROOT=", line):
            root_assigns += 1
        if re.match(r"\s*set\s+(?:\+[a-z]*e[a-z]*\b|\+o\s+errexit\b)",
                    stripped):
            errs.append(f"mini-build.sh:{i}: set +e antes da chamada "
                        "(falha do checker seria ignorada)")
        if depth == 0 and func == 0:
            if re.match(r"(?:exit|return|exec)\b", line):
                errs.append(f"mini-build.sh:{i}: {line.split()[0]} "
                            "top-level antes da chamada (morta)")
            if re.match(r"set\s+-[a-z]*e[a-z]*\b", stripped):
                errexit = True
        if re.match(r"\s*(?:function\s+)?[A-Za-z_][\w-]*\s*\(\)\s*\{",
                    line) and "}" not in line.split("{", 1)[1]:
            func += 1
        elif func and re.match(r"\}", line):
            func -= 1
        depth += len(re.findall(
            r"(?:^|[;&|])\s*(?:if|for|while|until|select|case)\b",
            stripped))
        depth -= len(re.findall(
            r"(?:^|[;&|])\s*(?:fi|done|esac)\b", stripped))
        if depth < 0:
            errs.append(f"mini-build.sh:{i}: bloco fecha sem abrir")
            depth = 0
    if heredoc is not None or depth or func:
        errs.append("mini-build.sh: chamada dentro de bloco/heredoc/"
                    f"funcao (depth={depth} func={func} "
                    f"heredoc={heredoc}, nunca executa)")
    if root_assigns != 1:
        errs.append(f"mini-build.sh: ROOT atribuido x{root_assigns} "
                    "antes da chamada (esperado 1)")
    if not errexit:
        errs.append("mini-build.sh: sem set -e top-level antes da "
                    "chamada (falha seria ignorada)")
    return errs


def check(root):
    errs = []
    cfg = root / "arch/arm64/configs"
    for name in ("rodin_defconfig", "seed-off.config"):
        path = cfg / name
        if not path.is_file():
            errs.append(f"ausente: {name}")
            continue
        vals, perrs = parse(path)
        errs += perrs
        for sym in PINNED_OFF:
            if vals.get(sym) != "n":
                errs.append(f"{name}: CONFIG_{sym} sem pin off "
                            f"(valor={vals.get(sym, 'AUSENTE')})")
    frags = sorted(cfg.glob("rodin-73-*.config"))
    if not frags:
        errs.append("nenhum fragmento rodin-73-*.config (fail-closed)")
    for frag in frags:
        vals, perrs = parse(frag)
        errs += perrs
        for sym in PINNED_OFF:
            if vals.get(sym) not in (None, "n"):
                errs.append(f"{frag.name}: CONFIG_{sym}={vals[sym]} "
                            "estrangeiro ligado em fragmento")
    mini = root / "scripts/ci/mini-build.sh"
    if not mini.is_file():
        errs.append("mini-build.sh ausente (checker orfao)")
    else:
        errs += wiring_errors(mini.read_text())
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(pathlib.Path(__file__)
                                           .resolve().parent.parent))
    args = ap.parse_args()
    try:
        errs = check(pathlib.Path(args.root))
    except OSError as exc:
        print(f"FAIL io: {exc}")
        return 2
    if errs:
        print(f"FAIL ethernet-ext ({len(errs)} erros)")
        for err in errs:
            print(" ", err)
        return 1
    print(f"PASS ethernet-ext: {len(PINNED_OFF)} pins off, "
          "fragmentos limpos, checker chamado no mini-build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
