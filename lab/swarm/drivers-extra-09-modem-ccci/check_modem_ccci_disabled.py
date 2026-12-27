#!/usr/bin/env python3
"""Guard fail-closed: modem CCCI MT6899 (mddriver/ccifdriver/dpmaif).

Linux 7.3 rodin, NAO-FLASHABLE, HW=0. Auditoria (lane drivers-extra 09):
  - 6.6: ccifdriver ficou UNBOUND porque ccci_ccif.ko nunca foi
    carregado; isso sozinho explica MD_BOOT_HS1_FAIL (handshake HS1
    nunca comeca sem o HIF de controle bound).
  - 7.3: nao existe driver CCCI integrado (mtk_t7xx e PCIe T7xx,
    outro hardware). Sem driver, flip status="okay" nao liga modem:
    so cria no orfao e convida meio-power/NVRAM. Logo okay = FAIL
    sempre neste estagio; se um driver aparecer, o flip exige
    revisao humana e este checker deve ser atualizado na mesma
    mudanca (fail-closed, nunca flip silencioso).
  - NVRAM sagrada: nada aqui abre dispositivo/particao, nao habilita
    modem/ModemManager, sem flash/reboot/UFS/DL0.

Valida na arvore (somente leitura):
  1. mt6899-modem.dtsi: os 3 nos, compatible/reg exatos do inventario
     6.6, status="disabled" exatamente uma vez por no, sem
     clocks/power-domains/supplies/reserved-memory (providers nao
     portados; phandle pendurado = defer/meio-power).
  2. dpmaif reg size == 0 (janela desconhecida no inventario; tamanho
     inventado = FAIL ate vir do DTB vendor).
  3. Nenhum mt6899*.dts* sobrescreve &mddriver/&ccifdriver/&dpmaif
     com status != "disabled", nem declara outro no com esses
     compatibles.
  4. Nenhum CONFIG_*CCCI/CCIF/DPMAIF*=y|m em configs/data.
  5. Reporta driver_present (compatible em drivers/); presenca nao
     autoriza flip (ver acima).
Exit: 0 PASS, 1 FAIL, 2 entrada ausente/ilegivel (fail-closed).
Uso: check_modem_ccci_disabled.py [RAIZ_DA_ARVORE]
"""
import re
import sys
from pathlib import Path

NODES = {
    "mddriver": ("mediatek,mddriver", [(0x0D180000, 0x2000)]),
    "ccifdriver": ("mediatek,ccci_ccif",
                   [(0x10209000, 0x1000), (0x1020A000, 0x1000)]),
    "dpmaif": ("mediatek,dpmaif", [(0x10014000, 0)]),
}
FORBIDDEN_PROPS = ("clocks", "power-domains", "reserved-memory",
                   "mediatek,md-supply", "vmd-supply", "dmas")
DTS_DIR = "arch/arm64/boot/dts/mediatek"


def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def _blocks(text):
    """(header, body) de cada bloco {..} de nivel superior."""
    out, depth, start, header = [], 0, None, ""
    i = 0
    while i < len(text):
        c = text[i]
        if c == "{":
            if depth == 0:
                start = i
                seg = text[:i]
                cut = max(seg.rfind(";"), seg.rfind("}"))
                header = seg[cut + 1:].strip()
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0 and start is not None:
                out.append((header, text[start + 1:i]))
                start = None
        i += 1
    return out


def _statuses(body):
    return re.findall(r'status\s*=\s*"([^"]*)"\s*;', body)


def check(root):
    errs = []
    root = Path(root)
    dts_dir = root / DTS_DIR
    modem = dts_dir / "mt6899-modem.dtsi"
    if not modem.is_file():
        return [f"ausente:{modem}"], None
    text = _strip_comments(modem.read_text(errors="strict"))

    seen = {}
    for header, body in _blocks(text):
        m = re.search(r"(?:^|\s)(\w+):\s*(\w+)@", header)
        if not m:
            continue
        label = m.group(1)
        if label in NODES:
            if label in seen:
                errs.append(f"{label}:declarado-2x")
            seen[label] = body
    for label, (compat, regs) in NODES.items():
        body = seen.get(label)
        if body is None:
            errs.append(f"{label}:no-ausente")
            continue
        if f'compatible = "{compat}"' not in body:
            errs.append(f"{label}:compatible!={compat}")
        st = _statuses(body)
        if st != ["disabled"]:
            errs.append(f"{label}:status={st or 'ausente'}!=[disabled]")
        cells = [int(x, 0) for x in
                 re.findall(r"0x[0-9a-fA-F]+|\b\d+\b",
                            (re.search(r"reg\s*=\s*([^;]+);", body)
                             or [None, ""])[1])]
        want = [c for addr, size in regs for c in (0, addr, 0, size)]
        if cells != want:
            errs.append(f"{label}:reg={cells}!={want} "
                        "(dpmaif size 0=desconhecido, nao inventar)")
        for prop in FORBIDDEN_PROPS:
            if re.search(rf"(?:^|\s){re.escape(prop)}\s*=", body):
                errs.append(f"{label}:prop-proibida:{prop}")

    # Overrides em qualquer mt6899*.dts*: flip sem driver = FAIL.
    for f in sorted(dts_dir.glob("mt6899*.dts*")):
        t = _strip_comments(f.read_text(errors="strict"))
        for header, body in _blocks(t):
            m = re.search(r"&(mddriver|ccifdriver|dpmaif)\s*$", header)
            if m:
                st = _statuses(body)
                if st and st != ["disabled"]:
                    errs.append(f"{f.name}:&{m.group(1)}:flip:{st}")
            for compat, _ in NODES.values():
                if f.name != "mt6899-modem.dtsi" and \
                        f'compatible = "{compat}"' in body:
                    errs.append(f"{f.name}:compatible-duplicado:{compat}")

    # CONFIG habilitando CCCI/CCIF/DPMAIF = FAIL.
    for base in ("arch/arm64/configs", "data"):
        d = root / base
        if not d.is_dir():
            continue
        for f in sorted(p for p in d.rglob("*") if p.is_file()):
            try:
                t = f.read_text(errors="strict")
            except (OSError, UnicodeDecodeError) as e:
                # Fail-closed: arquivo ilegivel/nao-UTF8 em configs/data
                # pode esconder CONFIG_*CCCI*=y; pular = PASS vacuo.
                errs.append(f"{f.relative_to(root)}:ilegivel:"
                            f"{type(e).__name__} (scan CCCI incompleto)")
                continue
            for line in t.splitlines():
                if re.match(r"CONFIG_[A-Z0-9_]*(CCCI|CCIF|DPMAIF)"
                            r"[A-Z0-9_]*=[ym]\b", line.strip()):
                    errs.append(f"{f.relative_to(root)}:{line.strip()}")

    # Driver presente? So reporta; nao autoriza flip (HW=0).
    driver_present = False
    drv = root / "drivers"
    if drv.is_dir():
        for f in drv.rglob("*.[ch]"):
            try:
                t = f.read_text(errors="ignore")
            except OSError as e:
                errs.append(f"{f.relative_to(root)}:driver-ilegivel:"
                            f"{type(e).__name__} (scan CCCI incompleto)")
                continue
            if any(c in t for c, _ in NODES.values()):
                driver_present = True
                break
    return errs, driver_present


def main(argv):
    root = argv[1] if len(argv) > 1 else "."
    try:
        errs, driver_present = check(root)
    except (OSError, UnicodeDecodeError) as e:
        print(f"FAIL entrada ilegivel (fail-closed): {e}")
        return 2
    if errs and errs[0].startswith("ausente:"):
        print(f"FAIL {errs[0]} (fail-closed)")
        return 2
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        print(f"driver_ccci_presente={driver_present} "
              "(flip sem driver nao liga modem; HS1 impossivel)")
        return 1
    print("PASS modem CCCI disabled mddriver/ccifdriver/dpmaif "
          f"driver_ccci_presente={driver_present} "
          "(NAO-FLASHABLE HW=0, NVRAM intocada)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
