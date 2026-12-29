#!/usr/bin/env python3
# check-matrix-21.py -- unica matrix permitida nos workflows de gate:
# job mapa-21 do ci-apply-check, 21 celulas patch-subsistema em
# paralelo hosted (lane1 cimatrix). Matrix vazia/citada/flow pula o
# job verde ou esconde a forma dos grep: aqui a forma e EXATA e
# fail-closed. Qualquer outra strategy/matrix, em qualquer workflow,
# reprova. NAO-FLASHABLE, HW=0.
# Uso: python3 scripts/ci/check-matrix-21.py [--root DIR]
import pathlib
import re
import sys

CELULAS = ["boot-dt", "clocks", "pinctrl", "iommu-smi", "display",
           "gpu", "touch", "audio", "modem-ccci", "wifi-bt",
           "gps-connsys", "camera", "sensores", "termica-lvts",
           "charger", "usb", "ufs", "suspend", "opp-cpufreq", "nfc",
           "fingerprint"]
ALVO = "ci-apply-check.yml"
RE_PLAIN = re.compile(r"^(\s+)(strategy|matrix):\s*$")
RE_CITADO_FLOW = re.compile(
    r"""["'](strategy|matrix)["']\s*:|[{,]\s*(strategy|matrix)\s*:""")


def checar(textos):
    """textos: {nome.yml: conteudo}. Devolve lista de erros."""
    erros = []
    if ALVO not in textos or not textos[ALVO].strip():
        return [f"{ALVO} ausente ou vazio (guarda nao executou)"]
    for nome, texto in sorted(textos.items()):
        for n, linha in enumerate(texto.splitlines(), 1):
            if linha.lstrip().startswith("#"):
                continue
            if RE_CITADO_FLOW.search(linha):
                erros.append(f"{nome}:{n}: strategy/matrix citado ou flow")
            m = RE_PLAIN.match(linha)
            if m and nome != ALVO:
                erros.append(f"{nome}:{n}: {m.group(2)} fora do {ALVO}")
            if re.match(r"^\s+(include|exclude):", linha):
                erros.append(f"{nome}:{n}: matrix include/exclude proibido")
    alvo = textos[ALVO]
    linhas = alvo.splitlines()
    plain = [(n, len(m.group(1)), m.group(2))
             for n, linha in enumerate(linhas, 1)
             if not linha.lstrip().startswith("#")
             for m in [RE_PLAIN.match(linha)] if m]
    if plain != [(plain[0][0], 4, "strategy"),
                 (plain[0][0] + 3, 6, "matrix")] if len(plain) == 2 else True:
        erros.append(f"{ALVO}: strategy/matrix plain={plain} "
                     "(esperado 1x strategy indent4 + 1x matrix indent6)")
    for chave, esperado in (("fail-fast", "false"),
                            ("max-parallel", "21")):
        achados = [ln.strip() for ln in linhas
                   if re.match(rf"^      {chave}:", ln)]
        if achados != [f"{chave}: {esperado}"]:
            erros.append(f"{ALVO}: {chave}={achados} "
                         f"(esperado [{chave}: {esperado}])")
    itens = []
    dentro = False
    for linha in linhas:
        if linha == "        celula:":
            dentro = True
            continue
        if dentro:
            m = re.match(r"^          - ([a-z0-9-]+)$", linha)
            if m:
                itens.append(m.group(1))
            else:
                dentro = False
    if itens != CELULAS:
        erros.append(f"{ALVO}: celulas={itens} != 21 exatas {CELULAS}")
    for padrao, rotulo, esperado in (
            (r"^  mapa-21:$", "job mapa-21", 1),
            (r"^    name: mapa-21 \(\$\{\{ matrix\.celula \}\}\)$",
             "name por celula", 1),
            # job serial + mapa-21: os dois hosted pinados
            (r"^    runs-on: ubuntu-24\.04$", "runs-on hosted pinado", 2),
            (r"^    timeout-minutes: 3$", "timeout job 3", 1),
            (r"^        celula:$", "eixo celula", 1),
            (r"persist-credentials: false$", "checkout sem credencial", 2),
            (r'^          python3 scripts/check-rodin-patch-subsistema'
             r'\.py --gate "\$\{\{ matrix\.celula \}\}"$',
             "gate de 1 celula", 1)):
        achados = len(re.findall(padrao, alvo, re.M))
        if achados != esperado:
            erros.append(f"{ALVO}: {rotulo} x{achados} "
                         f"(esperado {esperado})")
    return erros


def main(argv):
    root = pathlib.Path(argv[argv.index("--root") + 1]) \
        if "--root" in argv else pathlib.Path(".")
    wf_dir = root / ".github" / "workflows"
    textos = {p.name: p.read_text(encoding="utf-8", errors="strict")
              for p in sorted(wf_dir.glob("*.yml"))}
    if not textos:
        print(f"FAIL matrix-21: nenhum workflow em {wf_dir}",
              file=sys.stderr)
        return 1
    erros = checar(textos)
    if erros:
        for e in erros:
            print(f"FAIL matrix-21: {e}", file=sys.stderr)
        return 1
    print(f"matrix-21 OK: {len(CELULAS)} celulas paralelas hosted "
          f"no mapa-21, fail-fast false (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
