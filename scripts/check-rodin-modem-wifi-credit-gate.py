#!/usr/bin/env python3
# Gate contrato modem-ccci/wifi-bt fail-closed (rodin MT6899, 7.3).
#
# Os checkers por subsistema (modem-ccci-disabled, wifi-bt,
# connsys-disabled) provam "segue disabled". Este gate prova o
# contrato cruzado: nenhum dos dois pode ser HABILITADO (simbolo
# =y/m em qualquer config (recursivo, incl. subdir/symlink),
# status="okay"/"ok" em no modem/connsys ou
# override no rodin.dts) nem CREDITADO (doc/placar alegando
# prova/HW/funcional, numerador HW>0, ou remocao do declarado
# NAO-FLASHABLE/HW=0) sem prova D8+HW verificavel no HEAD:
#   - prova-d8: <relpath> sha256:<64hex> rc=0
#   - prova-hw: <relpath> sha256:<64hex> rc=0
# no doc do subsistema, exatamente uma por tipo, arquivos
# distintos dentro da arvore (sem absoluto/../symlink p/ fora),
# presente e sha256 batendo,
# e o declarado coerente (ENABLE_ALLOWED=1, sem HW=0). CCCI/CCIF
# sem HW = fail-closed: flip ou credito sem isso reprova aqui,
# antes de virar placar/boot. Estado declarado atual (HW=0,
# ENABLE_ALLOWED=0, tudo OFF/disabled) passa.
# Usage: check-rodin-modem-wifi-credit-gate.py [tree-root]
# Exit 0 = PASS, 1 = FAIL com motivos.
import hashlib
import pathlib
import re
import sys

SUBS = {
    "modem-ccci": {
        "doc": "docs/subsystems/modem-ccci.md",
        "symbols": re.compile(
            r"^\s*CONFIG_([A-Z0-9_]*(?:CCCI|CCIF|WWAN|RMNET|T7XX)"
            r"[A-Z0-9_]*)=([ym])\b", re.M),
        "dtsi": "arch/arm64/boot/dts/mediatek/mt6899-modem.dtsi",
        "labels": ("mddriver", "ccifdriver", "dpmaif"),
        "pins": {
            "arch/arm64/configs/rodin-73-modem-ccci-skeleton.config":
                ("MTK_CCCI_MT6899",),
            "arch/arm64/configs/rodin-73-modem-failclosed.config":
                ("WWAN", "RMNET", "WWAN_DEBUGFS"),
        },
    },
    "wifi-bt": {
        "doc": "docs/subsystems/wifi-bt.md",
        "symbols": re.compile(
            r"^\s*CONFIG_(MTK_WIFI_BT_MT6899|MTK_COMBO[A-Z0-9_]*|"
            r"CFG80211|MAC80211[A-Z0-9_]*|WLAN[A-Z0-9_]*|"
            r"BT(?:_[A-Z0-9]+)*|GNSS_MTK[A-Z0-9_]*)=([ym])\b", re.M),
        "dtsi": "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi",
        "labels": ("consys", "wifi", "bt", "connfem"),
        "pins": {
            "arch/arm64/configs/rodin-73-wifi-bt.config":
                ("MTK_WIFI_BT_MT6899",),
            "arch/arm64/configs/rodin-73-connsys.config":
                ("MTK_COMBO", "CFG80211", "MAC80211", "BT", "WLAN"),
        },
    },
}
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
GATES = "docs/GATES-E-PLACAR.md"
CONFIGS = "arch/arm64/configs"
CREDIT_DOCS = (GATES, "AGENTS.md", "docs/roadmap.md")
HW_NUM = re.compile(r"(?:HW|Hardware)\s*\**\s*([1-9]\d*)\s*/\s*190")
PROOF = re.compile(
    r"^-\s+prova-(d8|hw):\s+(\S+)\s+sha256:([0-9a-f]{64})\s+rc=0\s*$",
    re.M)
# "ok" e sinonimo DT de "okay": ambos habilitam o no.
STATUS_ON = re.compile(r'status\s*=\s*"(?:okay|ok)"')


def _read(root, rel, errs):
    try:
        return (root / rel).read_text()
    except OSError:
        errs.append(f"missing file {rel}")
        return None


def _strip_comments(txt):
    txt = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
    return re.sub(r"//.*", "", txt)


def _config_files(cfg_dir, errs):
    """Todos os arquivos sob configs/, recursivo e seguindo
    symlink de diretorio (com guarda anti-ciclo). Entrada que
    nao e arquivo nem diretorio (symlink quebrado, fifo) e
    erro: nada e pulado em silencio."""
    files, seen, stack = [], set(), [cfg_dir]
    while stack:
        d = stack.pop()
        real = d.resolve()
        if real in seen:
            continue
        seen.add(real)
        try:
            entries = sorted(d.iterdir())
        except OSError:
            errs.append(f"unreadable dir {d}")
            continue
        for e in entries:
            if e.is_dir():
                stack.append(e)
            elif e.is_file():
                files.append(e)
            else:
                errs.append(f"entrada nao-regular em configs: {e}")
    return sorted(files)


def _label_bodies(code, label):
    """Corpos de &label { ... } com balanceamento de chaves:
    pega override inline e status apos no filho aninhado, que
    regex nao-gulosa ate o primeiro "};" perderia."""
    bodies = []
    for m in re.finditer(rf"&{label}\b\s*\{{", code):
        depth, i = 1, m.end()
        while i < len(code) and depth:
            if code[i] == "{":
                depth += 1
            elif code[i] == "}":
                depth -= 1
            i += 1
        bodies.append(code[m.end():i - 1] if depth == 0
                      else code[m.end():])
    return bodies


def _enabled(root, name, spec, errs):
    hits = []
    cfg_dir = root / CONFIGS
    if not cfg_dir.is_dir():
        errs.append(f"missing dir {CONFIGS}")
    else:
        for f in _config_files(cfg_dir, errs):
            try:
                txt = f.read_text(errors="replace")
            except OSError:
                errs.append(f"unreadable config {f}")
                continue
            for sym, val in spec["symbols"].findall(txt):
                hits.append(f"{f.relative_to(root)}: "
                            f"CONFIG_{sym}={val}")
    dtsi = _read(root, spec["dtsi"], errs)
    if dtsi is not None and STATUS_ON.search(_strip_comments(dtsi)):
        hits.append(f'{spec["dtsi"]}: status okay/ok')
    rodin = _read(root, RODIN, errs)
    if rodin is not None:
        code = _strip_comments(rodin)
        for label in spec["labels"]:
            for body in _label_bodies(code, label):
                if STATUS_ON.search(body):
                    hits.append(f"{RODIN}: &{label} status okay/ok")
    return hits


def _credited(root, name, doc_txt, errs):
    hits = []
    claim = re.compile(
        rf"{re.escape(name)}[\s\S]{{0,80}}?(?:creditad|"
        rf"provad[oa]\s+em\s+HW|"
        rf"hardware\s+provado|funcional\s+em\s+HW|PASS\s+HW)", re.I)
    for rel in CREDIT_DOCS + (SUBS[name]["doc"],):
        txt = doc_txt if rel == SUBS[name]["doc"] else _read(
            root, rel, [])  # roadmap opcional: ausencia nao credita
        if txt is None:
            continue
        if claim.search(txt):
            hits.append(f"{rel}: credito alegado p/ {name}")
        if HW_NUM.search(txt):
            hits.append(f"{rel}: numerador HW>0 sem atribuicao")
    if doc_txt is not None and (
            "NAO-FLASHABLE" not in doc_txt or "HW=0" not in doc_txt):
        hits.append(f"{SUBS[name]['doc']}: declarado "
                    "NAO-FLASHABLE/HW=0 removido")
    return hits


def _proof_ok(root, doc_txt):
    if doc_txt is None:
        return False
    entries = PROOF.findall(doc_txt)
    # Extras/duplicadas reprovam: exatamente uma prova por tipo,
    # em arquivos distintos e dentro da arvore. Path absoluto,
    # "../" ou symlink p/ fora nao e prova do HEAD.
    if sorted(k for k, _, _ in entries) != ["d8", "hw"]:
        return False
    root_real = root.resolve()
    seen = set()
    for kind, rel, sha in entries:
        if pathlib.PurePosixPath(rel).is_absolute():
            return False
        p = (root / rel).resolve()
        if not p.is_relative_to(root_real) or p in seen:
            return False
        seen.add(p)
        if not p.is_file() or hashlib.sha256(
                p.read_bytes()).hexdigest() != sha:
            return False
    return True


def check(root):
    errs = []
    gates = _read(root, GATES, errs)
    _read(root, "AGENTS.md", errs)  # doc de credito obrigatorio;
    # so docs/roadmap.md e opcional (ver _credited)
    coherent_on = bool(gates) and "ENABLE_ALLOWED=1" in gates \
        and "ENABLE_ALLOWED=0" not in gates
    for name, spec in SUBS.items():
        doc = _read(root, spec["doc"], errs)
        for rel, syms in spec["pins"].items():
            txt = _read(root, rel, errs)
            if txt is None:
                continue
            for sym in syms:
                if txt.count(f"# CONFIG_{sym} is not set") != 1:
                    errs.append(f"{rel}: pin OFF {sym} ausente/"
                                "duplicado")
        hits = _enabled(root, name, spec, errs) + \
            _credited(root, name, doc, errs)
        if hits and not (coherent_on and _proof_ok(root, doc)):
            errs += [f"{name} habilitado/creditado sem prova "
                     f"D8+HW verificavel: {h}" for h in hits]
    if gates is not None and not coherent_on \
            and "ENABLE_ALLOWED=0" not in gates:
        errs.append(f"{GATES}: ENABLE_ALLOWED nao declarado")
    return errs


def main(argv):
    if len(argv) > 2:  # argumento extra nunca e ignorado
        print("FAIL modem-wifi-credit-gate: uso: "
              "check-rodin-modem-wifi-credit-gate.py [tree-root]")
        return 2
    root = pathlib.Path(argv[1]) if len(argv) > 1 else \
        pathlib.Path(__file__).resolve().parent.parent
    errs = check(root)
    if errs:
        print("FAIL modem-wifi-credit-gate:")
        for e in errs:
            print(f"  - {e}")
        return 1
    print("PASS modem-wifi-credit-gate: modem-ccci/wifi-bt "
          "disabled e sem credito, ou com prova D8+HW verificada")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
