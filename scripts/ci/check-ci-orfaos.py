#!/usr/bin/env python3
"""Ratchet de orfaos CI (rodin MT6899, NAO-FLASHABLE, HW=0).

Orfao = checker (scripts/check*.py|sh, scripts/ci/check*.py|sh) nao
EXECUTADO transitivamente pelos workflows e nao exercitado por
nenhum teste executado no CI, host test C (tests/host_test_*.c)
sem basename em teste executado nem workflow (cc direto no
guardas conta), ou teste (tests|scripts|tools, recursivo:
test_*.py|sh e *_test.py, fora do papel
test_swarm_*) nao executado (run-lane-tests explicitos/globs +
python3/bash direto em workflow ou script transitivamente
executado; glob de sintaxe nao conta).

Mencao nao e execucao (noite-0650 lane03, furo F4 da re-auditoria
0556): `test -s scripts/check-x.py`, `echo scripts/check-x.py`,
branch morta (`if false; then python3 scripts/check-x.py; fi`,
`false && ...`, `true || ...`), basename em string morta de teste
executado e `python3 tests/test_x.py` em comentario de workflow
NAO contam mais. Idem (caca-1035 lane07) interpretador fora de
posicao de comando: `echo python3 scripts/check-x.py`, corpo de
heredoc, `printf` com o comando em string e `- name: python3
scripts/check-x.py` -- string morta com cara de execucao. Conta execucao real: python3/bash/sh <script>,
exec direto em posicao de comando ("$root/scripts/check-x.sh"),
lista de `for` cujo corpo executa a variavel (inclusive loop de
basenames com python3 "$ROOT/scripts/$c"), e, em .py, literal em
chamada de execucao (subprocess/runpy/importlib/...) ou const de
caminho reusada em chamada. Checker exercitado por teste segue a
mesma regra: basename em literal de chamada de exec, argumento de
chamada em teste com API de exec, ou const reusada em chamada --
string morta/atribuicao sem reuso nao exercita.

Referencia quebrada tambem reprova: workflow/script transitivo
executando scripts/... inexistente, test -s/-f de inexistente, ou
teste explicito/direto ausente, nao passa silencioso.

Escape de nome/lugar (noite-0753 caca3b lane05): o universo era
so scripts/(ci/)?check* -- um scripts/verify-x.py, scripts/
gate-x.py ou tools/check-x.py novo nunca era candidato e
passava invisivel (hoje: 0 verify/gate em scripts/, 0 checker
fora de scripts/+lab/). Agora verify*/gate* em scripts/(ci/) e
(check|verify|gate)[-_]*(.py|.sh) em qualquer lugar fora de
lab/ sao candidatos. Idem (vigia-0405 lane5) checker em
subdir de scripts/ (scripts/tests/, scripts/extra/,
scripts/ci/sub/) ou com maiuscula no nome (Check-x.py): o walk
so appendava fora de scripts/ e o glob e minusculo, entao os
dois passavam invisiveis; agora o walk appenda tudo fora de
lab/ (dedupe com os globs) e o nome casa (?i). lab/ e
allowlist explicita de papel: 80
check_*.py de swarm/orch/metodologia (fixtures, pins velhos,
double-count se plugados); promover um deles = mover para
scripts/, onde o ratchet cobra execucao. Lab e contado e
impresso (lab_papel=N), nunca silencioso.

Baseline scripts/ci/ci-orfaos-baseline.txt lista os orfaos
conhecidos (FAIL/hang/pin velho, nao plugaveis sem correcao).
FAIL se: orfao novo fora da baseline (mutante), entrada da
baseline que deixou de ser orfa/inexistente (ratchet so encolhe:
plugou, remove a linha), linha duplicada/malformada na baseline,
ou referencia quebrada. Enforcement apenas, zero celula.

Exercitado por teste = basename como token com fronteira
(noite-0650 caca3 lane3): substring de nome maior
(xcheck-x.py.bak, check-x.py.orig) NAO exercita check-x.py;
antes `basename in texto` mascarava o orfao e ainda forcava
remover a linha da baseline como "obsoleta".

Mencao shell/YAML tambem nao executa (caca fail-open 04):
echo/printf/: citando o comando, name: de step, corpo de
heredoc, funcao shell nunca chamada e branch morta
`if ! true`/`while false` nao contam; arquivo nao-UTF8 e
FAIL nomeado (errors="ignore" remontava o nome do checker).
"""
import argparse
import glob
import os
import re
import sys

REF = r"scripts/[A-Za-z0-9_./-]+\.(?:py|sh)"
EXEC_API = re.compile(
    r"(subprocess|Popen|check_output|check_call|runpy|importlib|"
    r"os\.system|os\.exec|\brun\(|\bcall\(|SourceFileLoader|"
    r"spec_from_file_location)")


def read(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8", errors="strict") as f:
        return f.read()


def code_only(text):
    """Remove docstrings e comentarios (linha inteira e inline):
    mencao em prosa (ex.: check-scp-mt6899.sh na docstring do
    teste do sucessor, ou '# scripts/check-x.py' no fim de uma
    linha de workflow/Python) nao e execucao nem referencia de
    CI. Fail-closed: '#' em string pode esconder referencia real
    na mesma linha e gerar orfao visivel, nunca mascara um."""
    text = re.sub(r'"""(?:.|\n)*?"""', "", text)
    text = re.sub(r"'''(?:.|\n)*?'''", "", text)
    return "\n".join(re.sub(r"\s#.*$", "", ln)
                     for ln in text.splitlines()
                     if not ln.strip().startswith("#"))


def exercised(checker, exec_text):
    """Basename como token inteiro: fronteira = nao [A-Za-z0-9_.-]
    dos dois lados (aspas/barra/espaco valem; prefixo/sufixo de
    nome maior nao). Referencia legitima (path completo ou
    basename entre aspas) continua contando."""
    pat = re.compile(r"(?<![A-Za-z0-9_.-])"
                     + re.escape(os.path.basename(checker))
                     + r"(?![A-Za-z0-9_.-])")
    return any(pat.search(t) for t in exec_text)


def strip_yaml_if_false(text):
    """Step/job com `if: false` nunca roda: remove a linha e o
    bloco irmao (run:/uses:/steps: no mesmo nivel, corpo mais
    indentado) ate o proximo item menos indentado."""
    lines = text.splitlines()
    out, i = [], 0
    pat = re.compile(r"^(\s*)(-\s+)?if:\s*['\"]?(?:false|"
                     r"\$\{\{\s*false\s*\}\})['\"]?\s*$")
    while i < len(lines):
        m = pat.match(lines[i])
        if not m:
            out.append(lines[i]); i += 1; continue
        indent = len(m.group(1)) + (2 if m.group(2) else 0)
        i += 1
        while i < len(lines):
            ln = lines[i]
            if not ln.strip():
                i += 1; continue
            ind = len(ln) - len(ln.lstrip())
            if ind > indent or (ind == indent
                                 and not ln.lstrip().startswith("- ")):
                i += 1; continue
            break
    return "\n".join(out)


def strip_dead_functions(text):
    """Funcao shell definida e nunca chamada: corpo e string
    morta (`morto() { python3 scripts/check-x.py; }`)."""
    pat = re.compile(r"(?m)^[ \t]*(?:function[ \t]+)?"
                     r"([A-Za-z_][A-Za-z0-9_]*)[ \t]*\(\)[ \t]*\{.*?\}",
                     re.S)
    for m in list(pat.finditer(text)):
        resto = text[:m.start()] + text[m.end():]
        if not re.search(r"(?m)(?:^|[;&|]|\bthen\b|\bdo\b)\s*"
                         + re.escape(m.group(1)) + r"\b", resto):
            text = resto
    return text


def strip_dead_py(text):
    """Branch morta Python: bloco sob `if False:`/`while False:`/
    `if 0:`/`if not True:` nunca executa (else: seguinte e vivo
    e fica)."""
    lines = text.splitlines()
    out, i = [], 0
    pat = re.compile(r"^(\s*)(?:if|while)\s+(?:False|0|not\s+True)"
                     r"\s*:\s*(.*)$")
    while i < len(lines):
        m = pat.match(lines[i])
        if not m:
            out.append(lines[i]); i += 1; continue
        indent = len(m.group(1)); i += 1
        if m.group(2).strip():
            continue
        while i < len(lines) and (not lines[i].strip()
                or len(lines[i]) - len(lines[i].lstrip()) > indent):
            i += 1
    return "\n".join(out)


def sem_strings(ln):
    """Apaga literais entre aspas: EXEC_API dentro de string
    ("subprocess.run(['scripts/check-x.py'])") e string morta,
    nao chamada."""
    return re.sub(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"",
                  "''", ln)


def strip_dead(text):
    """Remove branch morta shell: if false/0 ... fi, false && cmd,
    true || cmd. Execucao dentro dela nunca roda no CI.
    Corpo de heredoc tambem e string morta (caca-1035 lane07):
    `cat <<'EOF' ... python3 scripts/check-x.py ... EOF` so
    imprime o comando, nunca executa -- mas a linha do corpo
    comeca com o interpretador e casava como execucao."""
    text = re.sub(r"<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?"
                  r"[^\n]*\n(?:.*\n)*?[ \t]*\1[ \t]*(?:\n|$)",
                  "\n", text)
    text = re.sub(r"\bif\s+(?:false|0)\s*;\s*then\b.*?\bfi\b", "",
                  text, flags=re.S)
    text = re.sub(r"\bfalse\s*&&[^\n;|]*", "", text)
    text = re.sub(r"\btrue\s*\|\|[^\n;|]*", "", text)
    text = re.sub(r"\bwhile\s+(?:false|0)\s*;\s*do\b.*?\bdone\b",
                  "", text, flags=re.S)
    text = re.sub(r"\buntil\s+true\s*;\s*do\b.*?\bdone\b",
                  "", text, flags=re.S)
    text = strip_yaml_if_false(text)
    text = strip_dead_functions(text)
    return text


# Interpretador so conta em posicao de comando (caca-1035 lane07):
# inicio de linha, apos ; & | && || then/do/if/elif/else/while/
# until/{/!/substituicao de comando, ou `run:` de workflow, com
# atribuicoes de ambiente opcionais. `echo python3 scripts/x.py`,
# `printf '%s' 'python3 tests/test_x.py'` e `- name: python3
# scripts/x.py` sao string morta: o interpretador e argumento/
# rotulo, nao comando -- antes casavam e o orfao passava verde.
CMD_POS = (r"(?:(?:^|[;&|]|\bthen\b|\bdo\b|\bif\b|\belif\b|\belse\b"
           r"|\bwhile\b|\buntil\b|\{|\$\(|`|\brun:)\s*!?\s*"
           r"(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*"
           r"|^[ \t]*[A-Za-z_][A-Za-z0-9_]*\+?=\()")


def logical_lines(text):
    """Junta continuacoes (barra invertida e parenteses/colchetes
    abertos): CHECKER = ... \\ + basename na linha seguinte e uma
    atribuicao so."""
    out, buf, depth = [], "", 0
    for ln in text.splitlines():
        buf = f"{buf} {ln.strip()}" if buf else ln
        depth += ln.count("(") + ln.count("[") - ln.count(")") \
            - ln.count("]")
        if depth <= 0 and not ln.rstrip().endswith("\\"):
            out.append(buf)
            buf, depth = "", 0
    if buf:
        out.append(buf)
    return out


def exec_refs(rel, text):
    """Scripts realmente executados por um workflow/.sh/.py.
    Mencao (test -s, echo, read(), string morta) nao entra."""
    out = set()
    if rel.endswith(".py"):
        text = strip_dead(code_only(text))
        consts = {}
        for ln in logical_lines(text):
            for m in re.finditer(REF, ln):
                if EXEC_API.search(ln):
                    out.add(m.group(0))
                am = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", ln)
                if am:
                    consts.setdefault(am.group(1), set()).add(m.group(0))
        for name, refs in consts.items():
            for ln in logical_lines(text):
                if re.search(rf"\b{name}\b", ln) \
                        and EXEC_API.search(ln) \
                        and not re.match(rf"\s*{name}\s*=", ln):
                    out |= refs
        return out
    # shell / workflow YAML: interpretador em posicao de comando
    # + caminho (echo/printf/name: com python3 dentro nao conta);
    # branch morta/heredoc fora antes (if false nao executa)
    text = strip_dead(text)
    out |= set(re.findall(
        CMD_POS + r"(?:python3?|bash|sh)\s+(?:-[a-zA-Z]+\s+)*"
        r"[\"']?(?:\$\{?[A-Za-z_]+\}?/)?(" + REF + r")",
        text, flags=re.M))
    # exec direto em posicao de comando: "$root/scripts/check-x.sh" args
    out |= set(re.findall(
        r"(?:^|[;&|]|\bthen\b|\bdo\b)\s*"
        r"[\"'](?:\$\{?[A-Za-z_]+\}?/)?(" + REF + r")[\"']",
        text, flags=re.M))
    # lista de for executada via variavel (caminhos ou basenames)
    for m in re.finditer(r"\bfor\s+([A-Za-z_][A-Za-z0-9_]*)\s+in\s+"
                         r"((?:[^\n;]*\\\n)*[^\n;]*)", text):
        var, items = m.group(1), m.group(2)
        if re.search(r"\b(?:python3?|bash|sh)\s+[\"']?\$\{?" + var +
                     r"\b", text) or \
                re.search(r"(?:^|[;&|])\s*[\"']?\$\{?" + var + r"\b",
                          text, flags=re.M):
            out |= set(re.findall(REF, items))
        mdir = re.search(r"(scripts/(?:ci/)?)\$\{?" + var + r"\b", text)
        if mdir and re.search(r"\b(?:python3?|bash|sh)\s+[\"'][^\"']*"
                              r"scripts/(?:ci/)?\$\{?" + var + r"\b",
                              text):
            for bn in re.findall(r"\b(check[A-Za-z0-9_.-]+\.(?:py|sh))\b",
                                 items):
                out.add(mdir.group(1) + bn)
    return out


def test_exercised(basename, text):
    """Checker exercitado por teste executado: basename precisa
    estar em caminho que o teste executa (chamada de exec, argumento
    de chamada em teste com API de exec, ou const reusada em
    chamada). String morta nao exercita."""
    text = strip_dead_py(code_only(text))
    # mencao em print/assert/raise/len/repr nao exercita (residual
    # F4 noite-0842): basename como argumento de exibicao/assercao
    # e string morta, mesmo com API de exec em outro lugar do teste.
    nao_exec = re.compile(
        r"^\s*(?:print|assert\b|raise\b|self\.assert\w*|len|repr)\s*\(")
    # import do modulo do checker e execucao real (ex.:
    # test_pmdomain_gate importa check_mt6899_pmdomain).
    stem = re.escape(basename.rsplit(".", 1)[0])
    if re.search(rf"^\s*(?:from|import)\s+{stem}\b", text, re.M):
        return True
    if basename not in text:
        return False
    consts = set()
    for ln in logical_lines(text):
        if basename not in ln:
            continue
        if not re.search(r"[\"'][^\"']*" + re.escape(basename), ln):
            continue
        if EXEC_API.search(sem_strings(ln)):
            return True
        am = re.match(r"\s*(?:self\.)?([A-Za-z_][A-Za-z0-9_]*)\s*=", ln)
        if am:
            consts.add(am.group(1))
        elif "(" in ln or ln.rstrip().endswith((",", ")", "\\")):
            # argumento de chamada so exercita se a chamada e de
            # execucao (run/exec/check/roda/...): registra("check-x.py")
            # e string morta mesmo com subprocess em outro lugar.
            if EXEC_API.search(sem_strings(text)) \
                    and not nao_exec.match(ln) \
                    and re.search(r"(?i)\b\w*(?:run|exec|check|load|"
                                  r"spawn|invoke|call|roda|exercita|"
                                  r"dispara|main)\w*\s*\(", ln):
                return True
    for name in consts:
        for ln in logical_lines(text):
            if re.search(rf"\b{name}\b", ln) and "(" in ln \
                    and not nao_exec.match(ln) \
                    and (EXEC_API.search(sem_strings(ln))
                         or re.search(r"=\s*[\[(]", ln)
                         or re.search(r"(?i)\b\w*(?:run|exec|check|"
                                      r"load|spawn|invoke|call|roda|"
                                      r"exercita|dispara|main)\w*\s*\(",
                                      ln)) \
                    and not re.match(rf"\s*(?:self\.)?{name}\s*=", ln):
                return True
    return False


def orphans(root):
    # todos os workflows, nao so ci-*: kernel-modal.yml e
    # qemu-smoke.yml tambem executam scripts e uma referencia
    # quebrada neles nao pode passar silenciosa (furo F6)
    wf = sorted(glob.glob(os.path.join(root, ".github/workflows/*.yml"))
                + glob.glob(os.path.join(root,
                                         ".github/workflows/*.yaml")))
    wf = [os.path.relpath(p, root) for p in wf]
    if not wf:
        raise SystemExit("FAIL: nenhum workflow em .github/workflows/")
    wf_text = [read(root, f) for f in wf]
    # scripts EXECUTADOS transitivamente a partir dos workflows;
    # executado-mas-inexistente e FAIL, nunca skip silencioso.
    # test -s/-f de inexistente tambem e FAIL (existencia cobrada),
    # mas test -s sozinho nao torna o checker executado.
    queue = []
    broken = set()
    for f, t in zip(wf, wf_text):
        queue += sorted(exec_refs(f, t))
        for m in re.finditer(
                r"\btest\s+-[sf]\s+[\"']?(?:\$\{?[A-Za-z_]+\}?/)?("
                + REF + r")", strip_dead(code_only(t))):
            if not os.path.isfile(os.path.join(root, m.group(1))):
                broken.add(m.group(1))
    referenced = set()
    while queue:
        p = queue.pop()
        if p in referenced or p in broken:
            continue
        if not os.path.isfile(os.path.join(root, p)):
            broken.add(p)
            continue
        referenced.add(p)
        queue += sorted(exec_refs(p, read(root, p)))
    # testes executados: explicitos+globs do run-lane + direto no
    # workflow (codigo, nao comentario) + teste em scripts/
    # executado por script transitivo
    # (ex.: mini-build.sh -> scripts/test-check-series-*.py)
    executed = set()
    lane = os.path.join(root, "scripts/ci/run-lane-tests.sh")
    if os.path.isfile(lane):
        txt = code_only(read(root, "scripts/ci/run-lane-tests.sh"))
        m = re.search(r"explicitos=\((.*?)\)", txt, re.S)
        if m:
            executed |= set(re.findall(
                r"(?:tests|scripts|tools)(?:/[A-Za-z0-9_.-]+)*/"
                r"(?:test[-_][A-Za-z0-9_.-]+|[A-Za-z0-9_.-]+_test)"
                r"\.(?:py|sh)",
                m.group(1)))
    for pat in ("tests/test_73_real_*.py", "tests/test_rodin_audio_*.py"):
        executed |= {os.path.relpath(p, root)
                     for p in glob.glob(os.path.join(root, pat))}
    for t in wf_text:
        executed |= set(re.findall(
            CMD_POS + r"(?:python3|bash)\s+((?:tests|scripts|tools)"
            r"(?:/[A-Za-z0-9_.-]+)*/"
            r"(?:test[-_][A-Za-z0-9_.-]+|[A-Za-z0-9_.-]+_test)"
            r"\.(?:py|sh))",
            strip_dead(code_only(t)), flags=re.M))
    executed |= {p for p in referenced
                 if re.search(r"/(?:test[-_][^/]+|[^/]+_test)\.py$",
                              p)}
    broken |= {t for t in executed
               if not os.path.isfile(os.path.join(root, t))}
    exec_text = [read(root, t) for t in sorted(executed)
                 if os.path.isfile(os.path.join(root, t))]
    cand = []
    for pat in ("scripts/check*.py", "scripts/check*.sh",
                "scripts/ci/check*.py", "scripts/ci/check*.sh",
                "scripts/verify*.py", "scripts/verify*.sh",
                "scripts/ci/verify*.py", "scripts/ci/verify*.sh",
                "scripts/gate*.py", "scripts/gate*.sh",
                "scripts/ci/gate*.py", "scripts/ci/gate*.sh"):
        cand += [os.path.relpath(p, root)
                 for p in glob.glob(os.path.join(root, pat))]
    # checker fora de scripts/ (tools/, raiz, drivers/...):
    # candidato igual; lab/ = allowlist papel contada a parte.
    lab_papel = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for fn in filenames:
            if not re.fullmatch(
                    r"(?i)(check|verify|gate)[-_][^/]*\.(py|sh)",
                    fn):
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), root)
            if rel.startswith("lab" + os.sep):
                lab_papel += 1
            else:
                # vigia-0405 lane5: subdir de scripts/ e maiuscula
                # tambem sao candidatos (antes invisiveis); os de
                # scripts/ e scripts/ci/ duplicam o glob e o
                # sorted(set(cand)) abaixo dedupe.
                cand.append(rel)
    cand = sorted(set(cand))
    wf_code = [code_only(t) for t in wf_text]

    def wf_exec(c):
        # execucao direta em workflow de checker fora de scripts/
        # (exec_refs so conhece scripts/...); mencao nao conta.
        # scripts/ fica fora: exec_refs ja trata branch morta/
        # comentario/echo, e regex crua aqui mascararia o mutante
        # `if false; then python3 scripts/check-...` (caca3b fix).
        if c.startswith("scripts" + os.sep):
            return False
        return any(re.search(
            CMD_POS + r"(?:python3?|bash|sh)\s+[\"']?"
            r"(?:\$\{?[A-Za-z_]+\}?/)?" + re.escape(c) + r"\b",
            strip_dead(t), flags=re.M)
            for t in wf_code)

    orphan_checkers = sorted(
        c for c in cand if c not in referenced
        and not wf_exec(c)
        and not any(test_exercised(os.path.basename(c), t)
                    for t in exec_text))
    tests = []
    # recursivo + *_test.py + tools/ (noite-0753 caca3b lane04):
    # orfao nesses padroes era invisivel ao ratchet (mutante PASS).
    for pat in ("tests/**/test_*.py", "tests/**/*_test.py",
                "tests/**/test_*.sh", "scripts/**/test[-_]*.py",
                "scripts/**/*_test.py", "tools/**/test_*.py",
                "tools/**/*_test.py"):
        tests += [os.path.relpath(p, root)
                  for p in glob.glob(os.path.join(root, pat),
                                     recursive=True)]
    tests = sorted(set(tests))
    orphan_tests = sorted(
        t for t in tests if t not in executed
        and not os.path.basename(t).startswith("test_swarm_"))
    hosts = [os.path.relpath(p, root) for p in glob.glob(
        os.path.join(root, "tests/host_test_*.c"))]
    # host: basename como token em codigo vivo; echo/printf/
    # print/assert, branch morta e substring .bak nao exercitam
    # (antes `echo host_test_x.c` no workflow mascarava o orfao).
    host_text = [strip_dead(t) for t in wf_code] + [
        strip_dead_py(code_only(t)) for t in exec_text]
    nao_host = re.compile(
        r"^\s*(?:echo\b|printf\b|print\s*\(|assert\b|raise\b)")

    def host_ref(h):
        pat = re.compile(r"(?<![A-Za-z0-9_.-])"
                         + re.escape(os.path.basename(h))
                         + r"(?![A-Za-z0-9_.-])")
        return any(pat.search(ln) for t in host_text
                   for ln in t.splitlines() if not nao_host.match(ln))

    orphan_hosts = sorted(h for h in hosts if not host_ref(h))
    return (orphan_checkers, orphan_tests, len(cand), len(tests),
            sorted(broken), orphan_hosts, len(hosts), lab_papel)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--print-orphans", action="store_true")
    args = ap.parse_args()
    (oc, ot, n_check, n_test, broken, oh, n_host,
     lab_papel) = orphans(args.root)
    current = ({f"checker {c}" for c in oc}
               | {f"test {t}" for t in ot}
               | {f"host {h}" for h in oh})
    if args.print_orphans:
        print("\n".join(sorted(current)))
        for b in broken:
            print(f"broken {b}")
        return 1 if broken else 0
    base_path = os.path.join(args.root, "scripts/ci/ci-orfaos-baseline.txt")
    if not os.path.isfile(base_path):
        print("FAIL: baseline ausente scripts/ci/ci-orfaos-baseline.txt",
              file=sys.stderr)
        return 1
    lines = [ln.strip() for ln in read(
        args.root, "scripts/ci/ci-orfaos-baseline.txt").splitlines()
        if ln.strip() and not ln.strip().startswith("#")]
    baseline = set(lines)
    bad = sorted({ln for ln in lines if lines.count(ln) > 1}
                 | {ln for ln in lines
                    if not re.fullmatch(
                        r"(checker|test|host) [A-Za-z0-9_./-]+", ln)})
    new = sorted(current - baseline)
    stale = sorted(baseline - current)
    for b in broken:
        print(f"FAIL referencia quebrada (inexistente): {b}",
              file=sys.stderr)
    for b in bad:
        print(f"FAIL baseline duplicada/malformada: {b}",
              file=sys.stderr)
    for n in new:
        print(f"FAIL orfao novo fora da baseline: {n}", file=sys.stderr)
    for s in stale:
        print(f"FAIL baseline obsoleta (remover linha): {s}", file=sys.stderr)
    if broken or bad or new or stale:
        return 1
    print(f"OK orfaos CI ratchet: checkers={n_check} testes={n_test} "
          f"hosts={n_host} orfaos_conhecidos={len(current)} "
          f"(checker={len(oc)} test={len(ot)} host={len(oh)}) "
          f"lab_papel={lab_papel} "
          f"novos=0 quebradas=0")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL: entrada ilegivel/nao-UTF8 (fail-closed): {exc}")
        sys.exit(1)
