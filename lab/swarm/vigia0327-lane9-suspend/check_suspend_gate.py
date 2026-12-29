#!/usr/bin/env python3
"""Gate fail-closed suspend/resume (vigia 0327 lane9, nao-creditado).

Le uma fixture (diretorio) com:
  claim.json   {"suspend_enabled": bool, "suspend_credited": bool,
                "hw_proof": null | {"cycles": int, "resume_ok": bool,
                                    "wake_source": str, "log_sha256": hex64}}
  rodin.config fragmento de defconfig (CONFIG_X=y / # CONFIG_X is not set)
  board.dts    DTS/DTSI textual (subset: nos, labels, props ; e = valor;)

Regras (qualquer violacao, ausencia ou erro de parse => rc=1, fail-closed):
 1. Creditar suspend exige prova de HW completa (ciclos>=1, resume_ok,
    wake_source nomeado, sha256 do log). Sem prova: nunca credita.
    Prova parcial anexada tambem falha (nao vira meio-credito).
 2. suspend_enabled exige CONFIG_PM=y, CONFIG_PM_SLEEP=y e
    CONFIG_SUSPEND=y explicitos e coerentes no fragmento.
 3. suspend_enabled exige >=1 wakeup-source coerente no DTS.
 4. No com wakeup-source: status="okay" explicito, interrupts presente e
    interrupt-parent (proprio ou herdado de ancestral) resolvivel para um
    interrupt-controller existente com status="okay" explicito.
    Wakeup IRQ sem parent, parent inexistente/desabilitado ou sem
    interrupt-controller => falha.
 5. status="okay" indevido: filho okay sob ancestral disabled, ou
    wakeup-source okay sem IRQ/parent (regra 4), falha.
 6. Labels duplicados, schema desconhecido/tipos errados, arquivos
    ausentes ou DTS nao parseavel => falha.

Uso: check_suspend_gate.py <fixture_dir>
rc: 0 = PASS (coerente; credito so com prova HW), 1 = FAIL, 2 = uso.
"""
import json
import re
import sys
from pathlib import Path


class Node:
    def __init__(self, name, label, parent):
        self.name, self.label, self.parent = name, label, parent
        self.props = {}
        self.children = []

    def path(self):
        parts, n = [], self
        while n is not None and n.name != "/":
            parts.append(n.name)
            n = n.parent
        return "/" + "/".join(reversed(parts))

    def status(self):
        v = self.props.get("status")
        return v.strip().strip('"') if isinstance(v, str) else None


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def parse_dts(text):
    """Parser recursivo minimo; levanta ValueError em qualquer desvio."""
    text = strip_comments(text)
    # diretivas /dts-v1/; /plugin/; /include/ "..." nao sao aceitas aqui:
    # fixture deve ser autocontida (fail-closed).
    pos, n = 0, len(text)

    def skip_ws():
        nonlocal pos
        while pos < n and text[pos].isspace():
            pos += 1

    def parse_block(node):
        nonlocal pos
        while True:
            skip_ws()
            if pos >= n:
                raise ValueError("EOF dentro de bloco (falta '}')")
            if text[pos] == "}":
                pos += 1
                skip_ws()
                if pos < n and text[pos] == ";":
                    pos += 1
                return
            # le cabecalho ate '{' ou ';' respeitando strings e <...>
            start, depth, in_str = pos, 0, False
            while pos < n:
                c = text[pos]
                if in_str:
                    if c == '"':
                        in_str = False
                elif c == '"':
                    in_str = True
                elif c == "<":
                    depth += 1
                elif c == ">":
                    depth -= 1
                elif depth == 0 and c in "{;":
                    break
                elif depth == 0 and c == "}":
                    raise ValueError(f"token inesperado: {text[start:pos]!r}")
                pos += 1
            if pos >= n:
                raise ValueError("EOF sem '{' ou ';'")
            header = text[start:pos].strip()
            delim = text[pos]
            pos += 1
            if not header:
                raise ValueError("cabecalho vazio")
            if delim == ";":
                if "=" in header:
                    k, v = header.split("=", 1)
                    node.props[k.strip()] = v.strip()
                else:
                    node.props[header] = True
            else:
                m = re.fullmatch(r"(?:([\w-]+)\s*:\s*)?([\w@,.\-+]+|/)", header)
                if not m:
                    raise ValueError(f"no invalido: {header!r}")
                child = Node(m.group(2), m.group(1), node)
                node.children.append(child)
                parse_block(child)

    # nivel superior: exatamente um no raiz '/ { ... };'
    skip_ws()
    if pos >= n or text[pos] != "/":
        raise ValueError("fixture DTS deve comecar com no raiz '/'")
    pos += 1
    skip_ws()
    if pos >= n or text[pos] != "{":
        raise ValueError("esperado '{' apos no raiz '/'")
    pos += 1
    root = Node("/", None, None)
    parse_block(root)
    skip_ws()
    if pos != n:
        raise ValueError("lixo apos no raiz")
    return root


def walk(node):
    yield node
    for c in node.children:
        yield from walk(c)


def parse_config(text):
    cfg = {}
    for line in text.splitlines():
        line = line.strip()
        m = re.fullmatch(r"(CONFIG_\w+)=(y|m|n)", line)
        if m:
            cfg[m.group(1)] = m.group(2)
            continue
        m = re.fullmatch(r"#\s*(CONFIG_\w+) is not set", line)
        if m:
            cfg[m.group(1)] = "n"
    return cfg


def check_texts(claim_text, cfg_text, dts_text):
    """None em qualquer texto = arquivo ausente (fail-closed)."""
    errs = []
    try:
        if claim_text is None or cfg_text is None or dts_text is None:
            raise ValueError("arquivo da fixture ausente")
        claim = json.loads(claim_text)
        cfg = parse_config(cfg_text)
        root = parse_dts(dts_text)
    except Exception as e:  # fail-closed: ausencia/parse = FAIL
        return [f"fixture ilegivel/nao parseavel: {e}"]

    if not isinstance(claim, dict) or set(claim) != {
            "suspend_enabled", "suspend_credited", "hw_proof"}:
        return ["claim.json fora do schema estrito "
                "{suspend_enabled,suspend_credited,hw_proof}"]
    enabled, credited, proof = (claim["suspend_enabled"],
                                claim["suspend_credited"], claim["hw_proof"])
    if not isinstance(enabled, bool) or not isinstance(credited, bool):
        errs.append("suspend_enabled/suspend_credited devem ser bool")

    # Regra 1: credito so com prova HW completa; prova parcial falha.
    proof_ok = (
        isinstance(proof, dict)
        and set(proof) == {"cycles", "resume_ok", "wake_source", "log_sha256"}
        and isinstance(proof.get("cycles"), int) and proof["cycles"] >= 1
        and proof.get("resume_ok") is True
        and isinstance(proof.get("wake_source"), str)
        and bool(proof["wake_source"].strip())
        and isinstance(proof.get("log_sha256"), str)
        and re.fullmatch(r"[0-9a-f]{64}", proof["log_sha256"]) is not None)
    if proof is not None and not proof_ok:
        errs.append("hw_proof parcial/invalida anexada (fail-closed)")
    if credited and not proof_ok:
        errs.append("suspend CREDITADO sem prova de HW completa: proibido "
                    "(HW=0, nao-creditado ate prova em hardware)")
    if credited and not enabled:
        errs.append("suspend creditado mas suspend_enabled=false: incoerente")

    # Regra 2: config coerente explicita.
    if enabled:
        for k in ("CONFIG_PM", "CONFIG_PM_SLEEP", "CONFIG_SUSPEND"):
            if cfg.get(k) != "y":
                errs.append(f"{k}!=y explicito com suspend_enabled "
                            f"(valor={cfg.get(k)!r})")
    elif cfg.get("CONFIG_SUSPEND") == "y":
        errs.append("CONFIG_SUSPEND=y mas suspend_enabled=false: incoerente")

    # Labels / controllers
    labels = {}
    for node in walk(root):
        if node.label:
            if node.label in labels:
                errs.append(f"label duplicado: {node.label}")
            labels[node.label] = node

    # Regra 5a: filho okay sob ancestral disabled = status okay indevido.
    for node in walk(root):
        if node.status() == "okay":
            anc = node.parent
            while anc is not None:
                if anc.status() == "disabled":
                    errs.append(f"status okay indevido: {node.path()} sob "
                                f"ancestral disabled {anc.path()}")
                    break
                anc = anc.parent

    # Regras 3/4/5b: wakeup-source coerente.
    wake_nodes = [nd for nd in walk(root) if "wakeup-source" in nd.props]
    if enabled and not wake_nodes:
        errs.append("suspend_enabled sem nenhum wakeup-source no DTS")
    for node in wake_nodes:
        where = node.path()
        if node.status() != "okay":
            errs.append(f"wakeup-source sem status okay explicito em "
                        f"{where} (status={node.status()!r})")
        if "interrupts" not in node.props and \
                "interrupts-extended" not in node.props:
            errs.append(f"wakeup-source sem interrupts (wakeup IRQ) em {where}")
        # interrupt-parent proprio ou herdado
        parent_ref, cur = None, node
        while cur is not None and parent_ref is None:
            v = cur.props.get("interrupt-parent")
            if isinstance(v, str):
                m = re.search(r"<\s*&([\w-]+)\s*>", v)
                parent_ref = m.group(1) if m else ""
            cur = cur.parent
        if parent_ref is None:
            errs.append(f"wakeup IRQ sem interrupt-parent em {where}")
        elif parent_ref == "" or parent_ref not in labels:
            errs.append(f"interrupt-parent nao resolvivel "
                        f"(&{parent_ref}) em {where}")
        else:
            ctrl = labels[parent_ref]
            if "interrupt-controller" not in ctrl.props:
                errs.append(f"interrupt-parent &{parent_ref} sem "
                            f"interrupt-controller ({ctrl.path()})")
            if ctrl.status() != "okay":
                errs.append(f"interrupt-parent &{parent_ref} sem status "
                            f"okay explicito (status={ctrl.status()!r})")
    return errs


def read_fixture(fixture):
    fixture = Path(fixture)
    texts = []
    for name in ("claim.json", "rodin.config", "board.dts"):
        try:
            texts.append((fixture / name).read_text())
        except OSError:
            texts.append(None)
    return texts


def check(fixture):
    return check_texts(*read_fixture(fixture))


# Mutantes de 1 defeito sobre a fixture pass, em memoria (sem escrita):
# (nome, indice do texto 0=claim 1=config 2=dts, funcao de mutacao)
MUTANTS = [
    ("mut-creditado-sem-hw", 0, lambda t: re.sub(
        r'("suspend_credited"\s*:\s*)false', r"\1true", t)),
    ("mut-prova-parcial", 0, lambda t: re.sub(
        r'("hw_proof"\s*:\s*)null',
        r'\1{"cycles": 1, "resume_ok": true, '
        r'"wake_source": "pwrkey", "log_sha256": "abc"}', t)),
    ("mut-wakeup-sem-parent", 2, lambda t: re.sub(
        r"[^\n]*interrupt-parent[^\n]*\n", "", t)),
    ("mut-parent-inexistente", 2, lambda t: t.replace(
        "<&gic>", "<&gic_inexistente>")),
    ("mut-parent-disabled", 2, lambda t: re.sub(
        r'(interrupt-controller;\s*status = )"okay"', r'\1"disabled"', t)),
    ("mut-wakeup-disabled", 2, lambda t: re.sub(
        r'(wakeup-source;\s*status = )"okay"', r'\1"disabled"', t)),
    ("mut-wakeup-sem-irq", 2, lambda t: re.sub(
        r"[^\n]*interrupts =[^\n]*\n", "", t)),
    ("mut-okay-sob-disabled", 2, lambda t: t.replace(
        'status = "okay";', 'status = "disabled";', 1)),
    ("mut-config-incoerente", 1, lambda t: t.replace(
        "CONFIG_PM_SLEEP=y", "# CONFIG_PM_SLEEP is not set")),
    ("mut-sem-wakeup-source", 2, lambda t: re.sub(
        r"[^\n]*wakeup-source;[^\n]*\n", "", t)),
    ("mut-sem-claim", 0, lambda t: None),
]


def selftest(fixture):
    """Pass rc=0 + cada mutante rc!=0; mutacao nao aplicada = FAIL."""
    texts = read_fixture(fixture)
    bad = 0
    errs = check_texts(*texts)
    print(f"pass-nao-creditado rc={1 if errs else 0} (esperado 0)"
          + (f" :: FAIL: {errs[0]}" if errs else ""))
    bad += bool(errs)
    for name, idx, mutate in MUTANTS:
        mutated = list(texts)
        mutated[idx] = mutate(texts[idx]) if texts[idx] is not None else None
        if mutated[idx] == texts[idx]:
            print(f"{name} MUTACAO-NAO-APLICADA (fixture mudou?)")
            bad += 1
            continue
        errs = check_texts(*mutated)
        print(f"{name} rc={1 if errs else 0} (esperado !=0)"
              + (f" :: FAIL: {errs[0]}" if errs else " :: PASS INDEVIDO"))
        bad += not errs
    if bad:
        print(f"RESULTADO: FAIL ({bad} divergencias)")
        return 1
    print(f"RESULTADO: PASS (1 pass rc=0 + {len(MUTANTS)} mutantes rc!=0)")
    return 0


def main(argv):
    if len(argv) == 3 and argv[1] == "--selftest":
        return selftest(argv[2])
    if len(argv) != 2:
        print("uso: check_suspend_gate.py [--selftest] <fixture_dir>",
              file=sys.stderr)
        return 2
    errs = check(argv[1])
    if errs:
        for e in errs:
            print(f"FAIL: {e}")
        return 1
    print(f"PASS: {argv[1]} coerente (credito suspend so com prova HW)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
