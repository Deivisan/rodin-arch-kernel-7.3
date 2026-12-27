#!/usr/bin/env python3
"""dt-binding fase B (upstream) - helpers fail-closed. NAO-FLASHABLE, HW=0.

Subcomandos usados por scripts/ci/dt-binding-upstream.sh e pelos testes:
  overlay ROOT TREE   copia bindings/DTS/defconfig/dt-bindings p/ a arvore
                      pinada; colisao com arquivo upstream DIFERENTE = FAIL
                      (identico e registrado, nao sobrescreve em silencio)
  schema-files ROOT   imprime DT_SCHEMA_FILES (colon) da lista esperada,
                      conferindo conjunto exato em disco
  warnings LOG ALLOW  compara linhas "Warning:" do log com a allowlist
                      exata (nova ou obsoleta = FAIL, nos dois sentidos)
  baseline BASE LOG.. compara violacoes dt-validate (examples+DTB,
                      normalizadas sem path) com baseline exata/ratchet:
                      nova ou obsoleta = FAIL nos dois sentidos
  Ambos exigem exatamente uma diretiva "# expira: YYYY-MM-DD" no
  arquivo allowlist/baseline: ausente, duplicada, invalida ou
  vencida = FAIL (prazo so em comentario livre nunca expirava:
  caca4 08-allowlist-stale). --today YYYY-MM-DD injeta a data
  (teste), padrao hoje UTC, espelhando check-binding-shape.py.
  mutant NOME TREE    aplica mutante nomeado na arvore (o .sh restaura
                      via git checkout e confere hash; aqui so edita e
                      exige ancora unica, senao FAIL sem editar nada)

Nenhum subcomando mascara rc: erro = exit 1 nomeando arquivo/motivo.
"""
import datetime
import pathlib
import re
import shutil
import sys

BINDINGS = "Documentation/devicetree/bindings"
EXPECTED = "scripts/ci/dt-binding-expected.txt"
# Overlay minimo p/ dt_binding_check + DTB rodin (nao e o mini-build:
# sem drivers/Image). Includes do DTS/examples conferidos em 0fadc99:
# dt-bindings/clock/mt6899{,-mmsys}-clk.h, pinctrl/mt6899-pinfunc.h.
OVERLAY_FIXED = [
    "arch/arm64/configs/rodin_defconfig",
    "include/dt-bindings/clock/mt6899-clk.h",
    "include/dt-bindings/clock/mt6899-mmsys-clk.h",
    "include/dt-bindings/pinctrl/mt6899-pinfunc.h",
]
DTS_DIR = "arch/arm64/boot/dts/mediatek"
MAKEFILE_LINE = "dtb-$(CONFIG_ARCH_MEDIATEK) += mt6899-rodin.dtb"


def fail(msg):
    print(f"FAIL dt-binding-upstream: {msg}", file=sys.stderr)
    return 1


EXPIRA_RE = re.compile(r"^# expira: (\d{4}-\d{2}-\d{2})$")


def check_expira(path, today=None):
    """Prazo da allowlist/baseline: diretiva unica e nao vencida.

    Antes o prazo vivia so em comentario livre ("Revisar ate ..."),
    descartado pelo parser: violacao persistente passava verde para
    sempre, sem revalidacao. Retorna None (ok) ou 1 (FAIL nomeado).
    """
    hits = []
    for ln in path.read_text().splitlines():
        m = EXPIRA_RE.match(ln.strip())
        if m:
            hits.append(m.group(1))
    if len(hits) != 1:
        return fail(f"{path}: esperado exatamente um '# expira: "
                    f"YYYY-MM-DD', achados {len(hits)}")
    try:
        deadline = datetime.date.fromisoformat(hits[0])
    except ValueError:
        return fail(f"{path}: expira com data invalida: {hits[0]}")
    if today is None:
        today = datetime.datetime.now(datetime.timezone.utc).date()
    if deadline < today:
        return fail(f"allowlist/baseline VENCIDA {hits[0]}: {path} "
                    "(revalidar dono/prazo ou corrigir e remover)")
    return None


def expected_bindings(root):
    path = root / EXPECTED
    if not path.is_file():
        raise ValueError(f"ausente {EXPECTED}")
    rels = [ln.strip() for ln in path.read_text().splitlines()
            if ln.strip() and not ln.startswith("#")]
    if not rels or len(rels) != len(set(rels)):
        raise ValueError(f"{EXPECTED}: lista vazia ou com duplicado")
    on_disk = sorted(
        str(p.relative_to(root / BINDINGS))
        for p in (root / BINDINGS).rglob("*.yaml"))
    if sorted(rels) != on_disk:
        raise ValueError(
            f"conjunto bindings != {EXPECTED}: "
            f"so-na-lista={sorted(set(rels) - set(on_disk))} "
            f"so-em-disco={sorted(set(on_disk) - set(rels))}")
    return rels


def copy_checked(src, dst, label):
    if not src.is_file() or src.stat().st_size == 0:
        raise ValueError(f"overlay: fonte ausente/vazia {label}")
    if dst.exists():
        if dst.read_bytes() == src.read_bytes():
            print(f"overlay identico (mantido): {label}")
            return
        raise ValueError(
            f"overlay: colisao com upstream diferente: {label} "
            "(resolver no binding, nunca sobrescrever em silencio)")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    print(f"overlay copiado: {label}")


def cmd_overlay(root, tree):
    rels = expected_bindings(root)
    collisions = []
    for rel in rels:
        try:
            copy_checked(root / BINDINGS / rel, tree / BINDINGS / rel,
                         f"{BINDINGS}/{rel}")
        except ValueError as e:
            collisions.append(str(e))
    for rel in OVERLAY_FIXED:
        try:
            copy_checked(root / rel, tree / rel, rel)
        except ValueError as e:
            collisions.append(str(e))
    if collisions:
        raise ValueError("overlay: %d colisao(oes): %s" % (
            len(collisions), "; ".join(collisions)))
    dts = sorted((root / DTS_DIR).glob("mt6899*.dts*"))
    if not dts:
        raise ValueError(f"overlay: nenhum mt6899*.dts* em {DTS_DIR}")
    for src in dts:
        copy_checked(src, tree / DTS_DIR / src.name, f"{DTS_DIR}/{src.name}")
    mk = tree / DTS_DIR / "Makefile"
    if not mk.is_file():
        raise ValueError(f"overlay: ausente {DTS_DIR}/Makefile na arvore")
    lines = mk.read_text().splitlines()
    if lines.count(MAKEFILE_LINE) == 0:
        with mk.open("a") as fh:
            fh.write(MAKEFILE_LINE + "\n")
        print(f"overlay Makefile: linha dtb rodin adicionada")
    elif lines.count(MAKEFILE_LINE) > 1:
        raise ValueError("overlay: linha dtb rodin duplicada no Makefile")
    print(f"overlay OK: {len(rels)} bindings, {len(dts)} dts/dtsi")
    return 0


def cmd_schema_files(root):
    rels = expected_bindings(root)
    print(":".join(f"{BINDINGS}/{rel}" for rel in rels))
    print(f"DT_SCHEMA_FILES: {len(rels)} bindings", file=sys.stderr)
    return 0


def cmd_warnings(log_path, allow_path, today=None):
    if not log_path.is_file() or log_path.stat().st_size == 0:
        return fail(f"log ausente/vazio: {log_path}")
    if not allow_path.is_file():
        return fail(f"allowlist ausente: {allow_path}")
    rc = check_expira(allow_path, today)
    if rc is not None:
        return rc
    seen = sorted({ln.strip() for ln in log_path.read_text(
        errors="replace").splitlines() if ln.startswith("Warning:")})
    allowed = sorted({ln.strip() for ln in allow_path.read_text().splitlines()
                      if ln.strip() and not ln.startswith("#")})
    if seen != allowed:
        return fail(
            "warnings upstream divergem da allowlist exata "
            f"(novos={sorted(set(seen) - set(allowed))} "
            f"obsoletos={sorted(set(allowed) - set(seen))}); "
            "corrigir schema/DTS ou atualizar allowlist com motivo/prazo")
    print(f"warnings OK: {len(seen)} conhecidos, nenhum novo/obsoleto")
    return 0


# Mutantes: (arquivo na arvore, ancora unica, substituicao, agulha no log)
# A agulha e conferida pelo .sh: mutante que falha sem nomear a
# propriedade/schema nao prova nada (pode ser infra) e reprova o gate.
MUTANTS = {
    # Propriedade inventada em no com schema forte (pio/pinctrl).
    # dt-validate IGNORA unevaluated/required em no disabled (todos
    # os nos rodin sao disabled) e overrides posteriores recolocam
    # disabled: o mutante anexa override final okay+prop no board
    # DTS, senao passaria verde sem provar nada (medido 2026-12-26).
    "prop-inventada": (
        f"{DTS_DIR}/mt6899-rodin.dts",
        None,  # append no EOF (ultimo override vence)
        '\n&pio {\n\tstatus = "okay";\n\trodin-mutant-prop = <1>;\n};\n',
        "rodin-mutant-prop"),
    # #clock-cells errado no topckgen: remover required em no
    # disabled e escondido pelo dt-validate (idem acima); const
    # violado morde e nomeia a propriedade.
    "cells-errado": (
        f"{DTS_DIR}/mt6899-clocks.dtsi",
        None,  # ancora resolvida em apply_mutant (apos topckgen)
        None,
        "#clock-cells"),
    # example quebrado: compatible do example nao casa o schema;
    # dt_binding_check tem que nomear o binding/example.
    "example-quebrado": (
        f"{BINDINGS}/clock/mediatek,mt6899-clock.yaml",
        'compatible = "mediatek,mt6899-topckgen";',
        'compatible = "mediatek,mt6899-mutant";',
        "mt6899-mutant"),
}


def apply_mutant(name, tree):
    if name not in MUTANTS:
        raise ValueError(f"mutante desconhecido: {name} "
                         f"(validos: {sorted(MUTANTS)})")
    rel, anchor, repl, _needle = MUTANTS[name]
    path = tree / rel
    if not path.is_file():
        raise ValueError(f"mutante {name}: ausente {rel} na arvore")
    text = path.read_text()
    if name == "prop-inventada":
        if "rodin-mutant-prop" in text:
            raise ValueError("mutante prop-inventada: ja aplicado")
        text = text.rstrip("\n") + "\n" + repl
    elif name == "cells-errado":
        idx = text.find("mediatek,mt6899-topckgen")
        if idx < 0:
            raise ValueError("mutante cells-errado: topckgen ausente")
        sub = text[idx:]
        needle = "#clock-cells = <1>;"
        if needle not in sub:
            raise ValueError(
                "mutante cells-errado: #clock-cells nao achado "
                "apos topckgen (ancora mudou; atualizar mutante)")
        text = text[:idx] + sub.replace(needle, "#clock-cells = <2>;", 1)
    else:
        if text.count(anchor) != 1:
            raise ValueError(
                f"mutante {name}: ancora {anchor!r} ocorre "
                f"{text.count(anchor)}x em {rel} (esperado 1)")
        text = text.replace(anchor, repl, 1)
    path.write_text(text)
    print(f"mutante aplicado: {name} em {rel}")
    return 0


def normalize_validate(lines):
    out = set()
    for ln in lines:
        ln = ln.rstrip("\n")
        if not ln.strip() or ln.startswith("\t"):
            continue
        if ".dtb: " in ln:
            ln = ln.split(".dtb: ", 1)[1]
        out.add(ln.strip())
    return sorted(out)


def cmd_baseline(base_path, log_paths, today=None):
    if not base_path.is_file():
        return fail(f"baseline ausente: {base_path}")
    rc = check_expira(base_path, today)
    if rc is not None:
        return rc
    allowed = sorted({ln.strip() for ln in base_path.read_text().splitlines()
                      if ln.strip() and not ln.startswith("#")})
    seen = set()
    for log in log_paths:
        if not log.is_file():
            return fail(f"log ausente: {log}")
        seen.update(normalize_validate(
            log.read_text(errors="replace").splitlines()))
    seen = sorted(seen)
    if seen != allowed:
        return fail(
            "violacoes dt-validate divergem da baseline exata "
            f"(novas={sorted(set(seen) - set(allowed))} "
            f"obsoletas={sorted(set(allowed) - set(seen))}); "
            "corrigir schema/DTS ou atualizar baseline com dono/prazo")
    print(f"baseline OK: {len(seen)} violacoes conhecidas, ratchet fechado")
    return 0


def main(argv):
    today = None
    if "--today" in argv:
        i = argv.index("--today")
        if i + 1 >= len(argv):
            return fail("--today sem valor YYYY-MM-DD")
        try:
            today = datetime.date.fromisoformat(argv[i + 1])
        except ValueError:
            return fail(f"--today invalido: {argv[i + 1]}")
        argv = argv[:i] + argv[i + 2:]
    try:
        if len(argv) == 4 and argv[1] == "overlay":
            return cmd_overlay(pathlib.Path(argv[2]), pathlib.Path(argv[3]))
        if len(argv) == 3 and argv[1] == "schema-files":
            return cmd_schema_files(pathlib.Path(argv[2]))
        if len(argv) == 4 and argv[1] == "warnings":
            return cmd_warnings(pathlib.Path(argv[2]),
                                pathlib.Path(argv[3]), today)
        if len(argv) >= 4 and argv[1] == "baseline":
            return cmd_baseline(pathlib.Path(argv[2]),
                                [pathlib.Path(a) for a in argv[3:]],
                                today)
        if len(argv) == 4 and argv[1] == "mutant":
            return apply_mutant(argv[2], pathlib.Path(argv[3]))
        if len(argv) == 3 and argv[1] == "mutant-needle":
            if argv[2] not in MUTANTS:
                return fail(f"mutante desconhecido: {argv[2]}")
            print(MUTANTS[argv[2]][3])
            return 0
        if len(argv) == 2 and argv[1] == "mutant-list":
            print("\n".join(sorted(MUTANTS)))
            return 0
    except ValueError as exc:
        return fail(str(exc))
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
