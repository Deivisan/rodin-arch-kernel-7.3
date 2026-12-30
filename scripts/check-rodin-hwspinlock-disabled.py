#!/usr/bin/env python3
# Fail-closed: hwspinlock do MT6899 (rodin) fica desligado no 7.3.
# NAO-FLASHABLE, HW=0. Passar aqui nao autoriza flash/reboot/UFS.
#
# Furo fechado (caca8-06): rodin_defconfig + seed-off.config ligavam
# CONFIG_HWSPINLOCK=y (core) e o snapshot resolvido o allowlistava,
# mas nao ha provider nem consumidor: nenhum no DTS mt6899* com
# compatible hwspinlock/#hwlock-cells, nenhum hwlocks=, nenhum
# driver MTK de hwspinlock (upstream so tem OMAP/SPRD/STM32/QCOM/
# SUN6I/U8500) e nenhum select/depends local. Core residual ligado
# sem peca e o mesmo padrao que a lane1878 desligou p/ IOMMU logo
# abaixo no defconfig. Sem guarda, um hwlocks=<&x 999> ou provider
# estrangeiro =y entrava sem nenhum checker reprovar.
#
# Regras (arquivo ausente/vazio = FAIL, nunca skip):
#  1. rodin_defconfig + seed-off.config + rodin-73-hwspinlock.config
#     (canon do cabecalho do fragmento): pin OFF explicito unico
#     de CONFIG_HWSPINLOCK; zero =y/=m dele ou de CONFIG_HWSPINLOCK_*
#     (provider estrangeiro) em qualquer config de arch/arm64/configs.
#     Atribuicao com comentario trailing/espacos (`=y # ...`) conta
#     igual (lote 0452: escapava da regex `=(\S+)$`); forma ambigua
#     ou comentada com `=` reprova -- so o pin OFF exato passa.
#  2. DTS mt6899*.dts/.dtsi: zero hwlocks=/#hwlock-cells/hwspinlock
#     fora de comentario (sem provider/consumidor inventado).
#  3. resolved-config-allowlist.txt sem CONFIG_HWSPINLOCK e
#     check_resolved_config.py com CONFIG_HWSPINLOCK como chave real
#     do dict DENY (parse AST: chave comentada ou citada em string/
#     comentario NAO conta -- substring passava com o DENY desligado)
#     (select futuro que religar o core reprova no resolvido).
# Ligar exige provider MT6899 medido (binding+driver+faixa de ids)
# + flip deliberado aqui, no DTS e no DENY. Uso: [--root <repo>]
import argparse
import ast
import re
import sys
from pathlib import Path


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    fails = []

    def read(rel):
        p = root / rel
        if not p.is_file() or not p.read_text(errors="strict").strip():
            fails.append(f"ausente/vazio: {rel}")
            return ""
        return p.read_text(errors="strict")

    for rel in ("arch/arm64/configs/rodin_defconfig",
                "arch/arm64/configs/seed-off.config",
                "arch/arm64/configs/rodin-73-hwspinlock.config"):
        text = read(rel)
        pins = len(re.findall(r"^# CONFIG_HWSPINLOCK is not set$",
                              text, flags=re.M))
        if pins != 1:
            fails.append(f"{rel}: pin OFF de CONFIG_HWSPINLOCK "
                         f"esperado 1, achado {pins}")
    cfg_dir = root / "arch/arm64/configs"
    cfgs = sorted(cfg_dir.glob("*.config")) + \
        [cfg_dir / "rodin_defconfig"]
    if not cfgs:
        fails.append("nenhum config em arch/arm64/configs")
    def scan_assignments(name, text):
        # Lote 0452: `CONFIG_HWSPINLOCK=y # comentario` escapava da
        # regex antiga `^...=(\S+)$`. Atribuicao do core/provider
        # reprova com ou sem comentario trailing/espacos; linha que
        # menciona o simbolo com `=` fora da gramatica simples
        # (ambigua ou comentada) tambem reprova. So o pin OFF
        # exato e aceito.
        for line in text.splitlines():
            if line == "# CONFIG_HWSPINLOCK is not set":
                continue
            m = re.match(r"\s*(CONFIG_HWSPINLOCK\w*)\s*=\s*(\S+?)"
                         r"\s*(?:#.*)?$", line)
            if m:
                fails.append(f"{name}: {m.group(1)}={m.group(2)} "
                             "(core/provider hwspinlock sem peca "
                             "MT6899)")
            elif re.search(r"CONFIG_HWSPINLOCK\w*\s*=", line):
                fails.append(f"{name}: forma ambigua/comentada de "
                             f"CONFIG_HWSPINLOCK*: {line.strip()!r}")

    for p in cfgs:
        if not p.is_file():
            fails.append(f"ausente: {p.relative_to(root)}")
            continue
        scan_assignments(p.name, p.read_text(errors="strict"))

    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    dts = sorted(dts_dir.glob("mt6899*.dts")) + \
        sorted(dts_dir.glob("mt6899*.dtsi"))
    if not dts:
        fails.append("nenhum mt6899*.dts/.dtsi encontrado")
    for p in dts:
        body = strip_comments(p.read_text(errors="strict"))
        for tok in (r"\bhwlocks\s*=", r"#hwlock-cells", r"hwspinlock"):
            if re.search(tok, body, flags=re.I):
                fails.append(f"{p.name}: token proibido {tok!r} "
                             "(provider/consumidor sem prova)")

    allow = read("scripts/ci/resolved-config-allowlist.txt")
    scan_assignments("resolved-config-allowlist.txt", allow)
    resolved = read("scripts/ci/check_resolved_config.py")
    deny_keys = None
    try:
        tree = ast.parse(resolved)
    except SyntaxError:
        tree = None
    if tree is not None:
        for node in tree.body:
            if (isinstance(node, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "DENY"
                            for t in node.targets)
                    and isinstance(node.value, ast.Dict)):
                deny_keys = {k.value for k in node.value.keys
                             if isinstance(k, ast.Constant)
                             and isinstance(k.value, str)}
    if deny_keys is None:
        fails.append("check_resolved_config.py sem dict DENY "
                     "parseavel (AST)")
    elif "CONFIG_HWSPINLOCK" not in deny_keys:
        fails.append("check_resolved_config.py sem CONFIG_HWSPINLOCK "
                     "como chave real do DENY (comentario nao conta)")

    if fails:
        print("FAIL hwspinlock-disabled:", file=sys.stderr)
        for f in fails:
            print(f"  - {f}", file=sys.stderr)
        return 1
    print("OK hwspinlock-disabled: core OFF, sem provider/consumidor")
    return 0


if __name__ == "__main__":
    sys.exit(main())
