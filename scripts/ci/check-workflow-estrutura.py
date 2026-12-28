#!/usr/bin/env python3
# check-workflow-estrutura.py -- furos estruturais de workflow que os
# grep ancorados do ci-guardas nao viam (coord4-1109 lane06).
# NAO-FLASHABLE, HW=0. Fail-closed: qualquer violacao = rc 1 nomeando
# arquivo:linha. Somente stdlib (o job mini nao instala PyYAML).
#
# Furos fechados (todos validos em YAML/Actions e verdes nos grep
# atuais, que so ancoram a forma canonica top-level):
# 1. cancel: concurrency em nivel de JOB (indent 4) com
#    cancel-in-progress: true (indent 6) -- a contagem antiga so via
#    '^  cancel-in-progress:' e o group top-level continuava ok; o
#    job da main voltava a ser cancelado pelo push seguinte.
# 2. permissions: override em nivel de job em flow com escopo nao-
#    contents (permissions: {actions: write}; contents:write em flow
#    o ban antigo ja pegava), ou com espaco antes dos dois pontos
#    (permissions : write-all / actions : write) -- os bans plain
#    exigem 'chave:' colado e valor fora de flow.
# 3. shell: dentro do run block, 'exit 0' solto no inicio encerra o
#    step verde pulando o resto (ban antigo so pegava apos ||);
#    'set +o errexit/pipefail' desfaz o pipefail (ban so pegava
#    'set [+]e'); funcao-sombra (bash() { return 0; }) neutraliza a
#    linha ancorada do shard/checker sem tocar nela; trap ERR com
#    exit 0, exec, alias, hash -p e PATH/BASH_ENV= desviam o
#    interpretador sem chave env/shell. Excecao unica: ban e
#    ban_filtro do ci-guardas (helpers rc>=2 do caca-1109-10),
#    1x cada; duplicar/remover/outro workflow = FAIL.
# 4. shard: invocacao extra de run-lane-tests.sh no outro shard
#    (a contagem antiga so exigia 1x a linha certa; 2/2 extra no
#    testes-a passava e estourava o timeout de 4min do shard).
# 5. matrix/strategy exotico: anchor/alias/merge-key (<<: *a),
#    chave explicita (? strategy) e tag YAML (!!str strategy:)
#    importam strategy/permissions/concurrency sem a chave plain
#    aparecer; nenhum workflow atual usa anchor/alias/merge/tag,
#    entao banir a forma inteira nao quebra nada.
#
# Uso: python3 scripts/ci/check-workflow-estrutura.py [--root DIR]
# Sem --root, usa a raiz do repo (dois niveis acima deste script) se
# ela tiver .github/workflows, senao o diretorio atual.
import pathlib
import re
import sys

ESPERADOS = [
    "ci-apply-check.yml", "ci-build.yml", "ci-dtbs.yml",
    "ci-guardas.yml", "ci-testes-a.yml", "ci-testes-b.yml",
    "kernel-d8.yml", "kernel-modal.yml", "qemu-smoke.yml",
]
SHARD_CERTO = {"ci-testes-a.yml": "1/2", "ci-testes-b.yml": "2/2"}
# 6. CI dois niveis (27/12/2026): o grep inline do ci-guardas so
# exigia '**' presente nos pesados; acrescentar exclusao
# ('!drivers/**') mantendo '**' estreitava o filtro em silencio e
# o pesado pulava sem check vermelho. Whitelist EXATA: pesado tem
# exatamente 2 blocos paths (push+pull_request), cada um igual a
# lista abaixo, na ordem; leve/kernel-modal tem zero; paths-ignore
# e paths em flow reprovam em qualquer um.
PESADOS = {"ci-build.yml", "ci-dtbs.yml", "qemu-smoke.yml"}
PATHS_PESADO = [
    "**", "!docs/**", "!*.md", "!**/*.md", "!.github/ISSUE_TEMPLATE/**",
    "!.github/PULL_REQUEST_TEMPLATE.md", "!.github/CODEOWNERS",
]
RE_PATHS = re.compile(r"""^(\s*)["']?(paths|paths-ignore)["']?\s*:(.*)$""")
RE_ITEM_PATHS = re.compile(r"""^(\s*)-\s+["']([^"']*)["']\s*(?:#.*)?$""")


def blocos_paths(estruturais):
    """[(nlinha, [itens])] de cada bloco paths/paths-ignore.

    Item fora da forma canonica (sem aspas, flow, indent errado)
    entra como marcador '<forma-invalida:...>' p/ nunca igualar a
    whitelist. Bloco termina na primeira linha estrutural que nao
    e item/comentario/vazia com indent maior que o do paths.
    """
    blocos = []
    atual = None  # [nlinha, indent_paths, itens]
    for n, linha in estruturais:
        if not linha.strip() or linha.lstrip().startswith("#"):
            continue
        indent = len(linha) - len(linha.lstrip(" "))
        if atual is not None and indent > atual[1]:
            m = RE_ITEM_PATHS.match(linha)
            if m and len(m.group(1)) == atual[1] + 2:
                atual[2].append(m.group(2))
            else:
                atual[2].append(f"<forma-invalida:{linha.strip()}>")
            continue
        if atual is not None:
            blocos.append((atual[0], atual[2]))
            atual = None
        m = RE_PATHS.match(linha)
        if m:
            resto = m.group(3).strip()
            itens = []
            if m.group(2) == "paths-ignore":
                itens.append("<paths-ignore>")
            if resto:
                itens.append(f"<flow:{resto}>")
            atual = [n, len(m.group(1)), itens]
    if atual is not None:
        blocos.append((atual[0], atual[2]))
    return blocos

# --- linhas estruturais (fora de run block) ---
# concurrency/permissions so top-level (indent 0), 1x cada; qualquer
# outra ocorrencia (job/step, citada, espaco antes dos ':') reprova.
RE_TOPO = re.compile(r"""^(concurrency|permissions):\s*$""")
RE_CHAVE_TOPO = re.compile(
    r"""^(\s*)-?\s*["']?(concurrency|permissions)["']?\s*:""")
RE_FLOW_CHAVE = re.compile(
    r"""[{,]\s*["']?(concurrency|permissions|strategy|matrix|shell|"""
    r"""defaults|env|continue-on-error)["']?\s*:""")
# valor write em qualquer forma estrutural (plain/citado/flow/espaco)
RE_WRITE = re.compile(
    r"""(?:^|[{,])\s*["']?[a-z][a-z-]*["']?\s*:\s*["']?write(-all)?["']?"""
    r"""\s*(?:[,}]|#.*)?$""")
RE_WRITE_ALL = re.compile(r""":\s*["']?write-all["']?\s*(?:[,}]|#.*)?$""")
# YAML exotico: merge-key, anchor/alias como valor, chave explicita, tag
RE_EXOTICO = re.compile(
    r"""(?:^\s*<<\s*:|:\s*[&*][A-Za-z0-9_-]+\s*(?:#.*)?$|"""
    r"""^\s*\?\s+\S|^\s*-?\s*!![a-z]+\s)""")
# flow mapping como valor (exceto expressao ${{ }} do Actions)
RE_FLOW_VALOR = re.compile(r""":\s+\{(?!\{)""")
# 7. escape hex em string double-quoted estrutural: "\U00000069f"
#    decodifica p/ a chave 'if' no YAML (idem \U..70aths->paths,
#    \U..63ontinue-on-error, valor "\U..77rite"->write). O ban do
#    ci-guardas so cobria \uXXXX e \xXX (minusculos); \UXXXXXXXX
#    (maiusculo, 8 digitos) escapava dele e de todas as regex daqui,
#    que so veem a forma literal. Nenhuma linha estrutural legitima
#    usa escape hex (run block, onde os grep da guarda vivem, e
#    excluido), entao banir a forma inteira nao quebra nada.
RE_ESCAPE_HEX = re.compile(r"""\\(?:U[0-9a-fA-F]{8}|u[0-9a-fA-F]{4}|"""
                           r"""x[0-9a-fA-F]{2})""")

# --- conteudo de run block (shell) ---
RE_EXIT0 = re.compile(
    r"""(?:^|[;|&]|\|\||&&)\s*exit(?:\s+0)?\s*(?:;|#|$)""")
RE_SET_MAIS = re.compile(r"""(?:^|[;|&])\s*set\s+\+[a-z]""")
RE_FUNCAO = re.compile(
    r"""^\s*(?:function\s+)?([A-Za-z_][A-Za-z0-9_-]*)\s*\(\s*\)\s*\{""")
# Helpers legitimos do proprio ci-guardas (separam rc=1 limpo de
# rc>=2 guarda-quebrada); qualquer outra funcao e sombra. Exigir
# exatamente 1 definicao de cada: duplicar = redefinir p/ mascarar,
# remover = chamadas `if ban ...` viram rc127=limpo no if.
FUNCOES_PERMITIDAS = {"ci-guardas.yml": ("ban", "ban_filtro")}
RE_TRAP_ERR = re.compile(r"""\btrap\b[^#\n]*\bERR\b""")
RE_EXEC = re.compile(r"""^\s*exec\s+\S""")
RE_ALIAS_HASH = re.compile(r"""^\s*(?:alias\s|hash\s+-p\b)""")
RE_DESVIO_ENV = re.compile(
    r"""(?:^|[;|&])\s*(?:export\s+)?(?:PATH|BASH_ENV|ENV|ZDOTDIR)=""")
RE_SHARD = re.compile(r"""bash\s+scripts/ci/run-lane-tests\.sh\s+(\S+)""")


def linhas_run(texto):
    """Devolve (estruturais, run) como listas de (nlinha, linha).

    Run block = literal apos 'run: |' (ou >): linhas seguintes com
    indent maior que o da chave run, ou vazias. O resto e estrutural.
    """
    estruturais, run = [], []
    indent_run = None
    for n, linha in enumerate(texto.splitlines(), 1):
        if indent_run is not None:
            if not linha.strip():
                run.append((n, linha))
                continue
            indent = len(linha) - len(linha.lstrip(" "))
            if indent > indent_run:
                run.append((n, linha))
                continue
            indent_run = None
        m = re.match(r"^(\s*)-?\s*run:\s*[|>][+-]?\s*(?:#.*)?$", linha)
        if m:
            indent_run = len(m.group(1))
        estruturais.append((n, linha))
    return estruturais, run


# Exact files, including the deliberately hidden .config. The v4 uploader
# excludes hidden files by default; if-no-files-found only fails when all
# files are absent, not when a required member is silently omitted.
BUILD_UPLOAD_EXACT = [
    "      - name: artifact Image+DTB+System.map+sha (prova fora do log)",
    "        timeout-minutes: 5",
    "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02",
    "        with:",
    "          name: rodin-mini-${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}",
    "          if-no-files-found: error",
    "          include-hidden-files: true",
    "          retention-days: 14",
    "          path: |",
    "            .kernel-out/arch/arm64/boot/Image",
    "            .kernel-out/arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb",
    "            .kernel-out/.config",
    "            .kernel-out/System.map",
    "            .kernel-out/SHA256SUMS",
]


def checa_build_upload(estruturais):
    """Return a reason if the build artifact upload diverges from exact cohort.

    Structural lines only, exact canonical form, no conditions/wildcards
    or duplicate inputs. Hidden-file permission confined to this step.
    """
    limpas = [(n, re.sub(r"\s+#.*$", "", ln).rstrip()) for n, ln in estruturais
              if ln.strip() and not ln.lstrip().startswith("#")]
    uploads = [i for i, (_, ln) in enumerate(limpas)
               if "actions/upload-artifact@" in ln]
    hidden = [i for i, (_, ln) in enumerate(limpas)
              if re.match(r"^\s*[\"']?include-hidden-files[\"']?\s*:", ln)]
    if len(uploads) != 1 or len(hidden) != 1:
        return "upload-artifact/include-hidden-files devem aparecer exatamente 1x"
    idx = uploads[0]
    start = idx
    while start >= 0 and not re.match(r"^      - ", limpas[start][1]):
        start -= 1
    if start < 0:
        return "step upload do build ausente"
    # This is the final step; never allow alternate upload/block/if inputs.
    got = [ln for _, ln in limpas[start:]]
    if got != BUILD_UPLOAD_EXACT:
        return "step upload build fora da whitelist exata (inclui .config)"
    return None


def checa_workflow(nome, texto):
    erros = []

    def fail(n, msg):
        erros.append(f"{nome}:{n}: {msg}")

    estruturais, run = linhas_run(texto)
    if nome == "ci-build.yml":
        erro_upload = checa_build_upload(estruturais)
        if erro_upload:
            fail(0, erro_upload)
    blocos = blocos_paths(estruturais)
    if nome in PESADOS:
        if len(blocos) != 2:
            fail(0, f"pesado com {len(blocos)} bloco(s) paths "
                    f"(esperado 2: push+pull_request)")
        for n_bloco, itens in blocos:
            if itens != PATHS_PESADO:
                fail(n_bloco, f"paths fora da whitelist exata do "
                              f"pesado: {itens} != {PATHS_PESADO}")
    elif blocos:
        fail(blocos[0][0], f"leve com paths/paths-ignore "
                           f"(so pesado filtra): {blocos[0][1]}")
    topo = {"concurrency": 0, "permissions": 0}
    for n, linha in estruturais:
        if linha.lstrip().startswith("#"):
            continue
        m = RE_TOPO.match(linha)
        if m:
            topo[m.group(1)] += 1
            continue
        m = RE_CHAVE_TOPO.match(linha)
        if m:
            fail(n, f"{m.group(2)} fora do top-level canonico "
                    f"(override de job/step): {linha.strip()}")
        if RE_FLOW_CHAVE.search(linha):
            fail(n, f"chave sensivel em flow mapping: {linha.strip()}")
        if RE_WRITE.search(linha) or RE_WRITE_ALL.search(linha):
            fail(n, f"permissao write estrutural: {linha.strip()}")
        if RE_EXOTICO.search(linha):
            fail(n, f"YAML exotico (anchor/alias/merge/tag/chave "
                    f"explicita): {linha.strip()}")
        if RE_FLOW_VALOR.search(linha):
            fail(n, f"flow mapping como valor: {linha.strip()}")
        if RE_ESCAPE_HEX.search(linha):
            fail(n, f"escape hex em linha estrutural (chave/valor "
                    f"decodificado invisivel as regex): {linha.strip()}")
    for chave, qtd in topo.items():
        if qtd != 1:
            fail(0, f"{chave} top-level x{qtd} (esperado 1)")

    invocacoes_shard = []
    permitidas = FUNCOES_PERMITIDAS.get(nome, ())
    funcoes_vistas = {f: 0 for f in permitidas}
    for n, linha in run:
        if linha.lstrip().startswith("#"):
            continue
        if RE_EXIT0.search(linha):
            fail(n, f"exit 0/solto no run block (pula o resto verde): "
                    f"{linha.strip()}")
        if RE_SET_MAIS.search(linha):
            fail(n, f"set +x desfaz fail-closed: {linha.strip()}")
        m_funcao = RE_FUNCAO.search(linha)
        if m_funcao:
            if m_funcao.group(1) in funcoes_vistas:
                funcoes_vistas[m_funcao.group(1)] += 1
            else:
                fail(n, f"funcao-sombra no run block: {linha.strip()}")
        if RE_TRAP_ERR.search(linha):
            fail(n, f"trap ERR no run block: {linha.strip()}")
        if RE_EXEC.search(linha):
            fail(n, f"exec no run block: {linha.strip()}")
        if RE_ALIAS_HASH.search(linha):
            fail(n, f"alias/hash -p no run block: {linha.strip()}")
        if RE_DESVIO_ENV.search(linha):
            fail(n, f"PATH/BASH_ENV/ENV= no run block: {linha.strip()}")
        for m in RE_SHARD.finditer(linha):
            invocacoes_shard.append((n, m.group(1)))

    for funcao, qtd in funcoes_vistas.items():
        if qtd != 1:
            fail(0, f"funcao permitida {funcao} definida x{qtd} "
                    f"(esperado 1; duplicar/remover mascara guarda)")

    certo = SHARD_CERTO.get(nome)
    if certo is not None:
        if invocacoes_shard != [(invocacoes_shard[0][0], certo)] \
                if invocacoes_shard else True:
            fail(0, f"shard invocacoes={invocacoes_shard} "
                    f"(esperado 1x {certo})")
    elif invocacoes_shard:
        fail(invocacoes_shard[0][0],
             f"run-lane-tests fora dos shards: {invocacoes_shard}")
    return erros


def main(argv):
    root = None
    if "--root" in argv:
        root = pathlib.Path(argv[argv.index("--root") + 1])
    else:
        aqui = pathlib.Path(__file__).resolve()
        for cand in (aqui.parents[2], pathlib.Path.cwd()):
            if (cand / ".github" / "workflows").is_dir():
                root = cand
                break
        if root is None:
            root = pathlib.Path.cwd()
    wf_dir = root / ".github" / "workflows"
    erros = []
    for nome in ESPERADOS:
        arq = wf_dir / nome
        if not arq.is_file() or arq.stat().st_size == 0:
            erros.append(f"{nome}: ausente ou vazio em {wf_dir}")
            continue
        erros += checa_workflow(nome, arq.read_text(errors="strict"))
    if erros:
        for e in erros:
            print(f"FAIL estrutura workflow: {e}", file=sys.stderr)
        return 1
    print(f"estrutura workflows OK: {len(ESPERADOS)} workflows sem "
          f"override job-level/flow/exotico, shell sem exit0/set+/sombra, "
          f"shards 1/2+2/2 unicos (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
