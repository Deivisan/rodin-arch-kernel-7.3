#!/usr/bin/env python3
"""Gate anti-stale Rodin-Base (rodin MT6899, NAO-FLASHABLE, HW=0).

Problema (metodologia2 lane5, estudo lane8 + apply-sequencial lane7):
patch de lane nasce sobre uma main e e integrado horas/dezenas de
commits depois; o apply sequencial so descobre o stale no conflito,
tarde e sem nomear o atraso. Este gate cobra a base declarada ANTES
do apply, com numero decidivel.

Contrato: cada patch (format-patch) declara no preambulo, antes do
primeiro "diff --git", exatamente um trailer:

    Rodin-Base: <sha da main sobre a qual o patch foi feito>

Gate (snapshot unico da main viva p/ o lote inteiro, sem corrida
entre patches): para cada patch, na ordem do apply sequencial,

    atraso = commits em base..main  <= 30   (--max-commits)
    idade  = agora - data(base)     <= 48h  (--max-horas)

Os dois tetos valem juntos (fronteira inclusiva: 30 e 48h passam).
Base que nao e ancestral da main (divergiu/rebaseou p/ fora),
trailer ausente/malformado/duplicado, base inexistente, data futura
alem de 1h de skew, ou base que REGREDE entre patches sequenciais
(patch N+1 sobre base mais velha que a do N) = FAIL nomeando patch,
numero medido e teto. Trailer dentro do diff (linha +/contexto) nao
conta: so o preambulo vale, senao o conteudo forja a propria base.
Fail-closed: gh/git/fixture ilegivel = FAIL, nunca verde silencioso.

Uso (integrador, antes do apply-sequencial da lane7):
    check-rodin-base-stale.py patch1.patch [patch2.patch ...]
        # main viva via gh api (repo padrao abaixo)
    check-rodin-base-stale.py --git-tree DIR [--main-ref REF] patch...
        # main local (clone/worktree), sem rede
    check-rodin-base-stale.py --fixture GRAFO.json --agora ISO patch...
        # offline/teste: {"main": sha, "commits":
        #   [{"sha":..., "data": ISO, "pais":[sha...]}, ...]}
    --patch-texto TEXTO (repetivel) e --fixture-json JSON: fixture
    inline sem arquivo temporario. --json: resumo p/ ferramenta.

Plug no ci-guardas (antes de check-ci-orfaos; o teste roda offline):
    test -s scripts/ci/check-rodin-base-stale.py
    python3 scripts/ci/test_check_rodin_base_stale.py

Enforcement apenas, zero celula. NAO-FLASHABLE.
"""
import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone

TRAILER = re.compile(r"^Rodin-Base:[ \t]*([0-9a-f]{7,40})[ \t]*$",
                     re.MULTILINE)
TRAILER_LINHA = re.compile(r"^Rodin-Base:.*$", re.MULTILINE)


def parse_data(texto):
    dt = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def extrair_base(nome, texto):
    """(base, erro): trailer unico e valido no preambulo do patch."""
    preambulo = texto.split("\ndiff --git ", 1)[0]
    if preambulo.startswith("diff --git "):
        preambulo = ""
    linhas = TRAILER_LINHA.findall(preambulo)
    if not linhas:
        return None, (f"{nome}: sem trailer Rodin-Base no preambulo; "
                      "declare 'Rodin-Base: <sha da main>' na mensagem")
    if len(linhas) > 1:
        return None, (f"{nome}: {len(linhas)} trailers Rodin-Base "
                      f"({linhas}); exatamente um, sem ambiguidade")
    m = TRAILER.search(preambulo)
    if not m:
        return None, (f"{nome}: trailer malformado {linhas[0]!r}; "
                      "esperado 'Rodin-Base: <hex 7-40>'")
    return m.group(1), None


class Fixture:
    """Grafo JSON: atraso = |anc(main) - anc(base)|, ancestral exato."""

    def __init__(self, dados):
        self.main = dados["main"]
        self.commits = {c["sha"]: c for c in dados["commits"]}
        if self.main not in self.commits:
            raise ValueError(f"fixture: main {self.main} fora do grafo")
        self._anc = {}

    def ancestrais(self, sha):
        if sha not in self._anc:
            vistos, pilha = set(), [sha]
            while pilha:
                atual = pilha.pop()
                if atual in vistos or atual not in self.commits:
                    continue
                vistos.add(atual)
                pilha.extend(self.commits[atual].get("pais", []))
            self._anc[sha] = vistos
        return self._anc[sha]

    def resolver(self, base):
        hits = [s for s in self.commits if s.startswith(base)]
        return hits[0] if len(hits) == 1 else None

    def info(self, base):
        """(atraso|None se nao-ancestral, data_base, sha_resolvido)."""
        sha = self.resolver(base)
        if sha is None:
            return None, None, None
        data = parse_data(self.commits[sha]["data"])
        if sha not in self.ancestrais(self.main):
            return None, data, sha
        atraso = len(self.ancestrais(self.main) - self.ancestrais(sha))
        return atraso, data, sha

    def ancestral(self, velha, nova):
        a, b = self.resolver(velha), self.resolver(nova)
        return bool(a and b and a in self.ancestrais(b))


class Gh:
    """Main viva via gh api; compare da atraso e ancestralidade."""

    def __init__(self, repo):
        self.repo = repo
        self.main = self._api(f"repos/{repo}/commits/main")["sha"]
        self._cache = {}

    def _api(self, rota):
        r = subprocess.run(["gh", "api", rota],
                           capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise RuntimeError(f"gh api {rota}: {r.stderr.strip()[:200]}")
        return json.loads(r.stdout)

    def info(self, base):
        if base not in self._cache:
            cmp_ = self._api(
                f"repos/{self.repo}/compare/{base}...{self.main}")
            commit = self._api(f"repos/{self.repo}/commits/{base}")
            data = parse_data(commit["commit"]["committer"]["date"])
            # status do compare base...main: ahead = main a frente da
            # base (base ancestral); behind/diverged = nao-ancestral.
            atraso = (cmp_["ahead_by"] if cmp_["status"]
                      in ("ahead", "identical") else None)
            self._cache[base] = (atraso, data, commit["sha"])
        return self._cache[base]

    def ancestral(self, velha, nova):
        cmp_ = self._api(f"repos/{self.repo}/compare/{velha}...{nova}")
        return cmp_["status"] in ("ahead", "identical")


class GitLocal:
    """Main local: merge-base/rev-list, sem rede."""

    def __init__(self, tree, main_ref):
        self.tree = tree
        self.main = self._git("rev-parse", main_ref).strip()

    def _git(self, *args, ok_rc=(0,)):
        r = subprocess.run(["git", "-C", self.tree, *args],
                           capture_output=True, text=True, timeout=60)
        if r.returncode not in ok_rc:
            raise RuntimeError(
                f"git {' '.join(args)} rc={r.returncode}: "
                f"{r.stderr.strip()[:200]}")
        return r.stdout

    def info(self, base):
        try:
            sha = self._git("rev-parse", "--verify",
                            f"{base}^{{commit}}").strip()
        except RuntimeError:
            return None, None, None
        data = parse_data(
            self._git("log", "-1", "--format=%cI", sha).strip())
        if not self.ancestral(sha, self.main):
            return None, data, sha
        atraso = int(self._git(
            "rev-list", "--count", f"{sha}..{self.main}").strip())
        return atraso, data, sha

    def ancestral(self, velha, nova):
        r = subprocess.run(
            ["git", "-C", self.tree, "merge-base", "--is-ancestor",
             velha, nova], capture_output=True, text=True, timeout=60)
        if r.returncode not in (0, 1):
            raise RuntimeError(f"git merge-base rc={r.returncode}: "
                               f"{r.stderr.strip()[:200]}")
        return r.returncode == 0


def avaliar(patches, fonte, agora, max_commits, max_horas):
    """patches=[(nome,texto)] na ordem sequencial. Retorna (linhas,
    falhas): linha por patch com numero medido x teto."""
    linhas, falhas = [], []
    base_anterior = None
    for i, (nome, texto) in enumerate(patches, 1):
        rotulo = f"{i}/{len(patches)} {nome}"
        base, erro = extrair_base(nome, texto)
        if erro:
            linhas.append(f"FAIL {rotulo}: {erro}")
            falhas.append(erro)
            continue
        atraso, data, sha = fonte.info(base)
        if sha is None:
            erro = (f"{nome}: Rodin-Base {base} nao resolve na fonte "
                    "(inexistente ou ambiguo); rebaseie e atualize")
            linhas.append(f"FAIL {rotulo}: {erro}")
            falhas.append(erro)
            continue
        idade_h = (agora - data).total_seconds() / 3600
        motivos = []
        if atraso is None:
            motivos.append(
                f"base {sha[:12]} nao e ancestral da main "
                f"{fonte.main[:12]} (divergiu; atraso indecidivel)")
        elif atraso > max_commits:
            motivos.append(
                f"STALE atraso={atraso} commits > teto {max_commits}")
        if idade_h < -1:
            motivos.append(f"data da base {idade_h:.1f}h no futuro "
                           "(skew >1h; trailer/data nao confiavel)")
        elif idade_h > max_horas:
            motivos.append(
                f"STALE idade={idade_h:.1f}h > teto {max_horas}h")
        if base_anterior and not fonte.ancestral(base_anterior, sha):
            motivos.append(
                f"ordem sequencial: base {sha[:12]} regrede/diverge "
                f"da base anterior {base_anterior[:12]}")
        base_anterior = sha
        medido = (f"base={sha[:12]} atraso="
                  f"{atraso if atraso is not None else '?'}/{max_commits}"
                  f" idade={max(idade_h, 0):.1f}h/{max_horas}h "
                  f"main={fonte.main[:12]}")
        if motivos:
            linhas.append(f"FAIL {rotulo} {medido}: "
                          + "; ".join(motivos)
                          + ". Rebaseie sobre a main viva, atualize "
                            "Rodin-Base e re-rode o apply sequencial.")
            falhas.extend(f"{nome}: {m}" for m in motivos)
        else:
            linhas.append(f"PASS {rotulo} {medido}")
    return linhas, falhas


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("patches", nargs="*", help="patches na ordem do apply")
    p.add_argument("--patch-texto", action="append", default=[],
                   help="patch inline (fixture; repetivel, ordem dada)")
    p.add_argument("--repo", default="Deivisan/rodin-arch-kernel-7.3")
    p.add_argument("--git-tree", help="clone local (dispensa gh)")
    p.add_argument("--main-ref", default="main")
    p.add_argument("--fixture", help="grafo JSON (arquivo)")
    p.add_argument("--fixture-json", help="grafo JSON inline")
    p.add_argument("--agora", help="ISO 8601 (padrao: agora UTC)")
    p.add_argument("--max-commits", type=int, default=30)
    p.add_argument("--max-horas", type=float, default=48)
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    if args.max_commits <= 0 or args.max_horas <= 0:
        p.error("tetos devem ser positivos")
    patches = []
    for caminho in args.patches:
        try:
            with open(caminho, encoding="utf-8") as f:
                patches.append((caminho, f.read()))
        except OSError as e:
            print(f"FAIL: patch ilegivel {caminho}: {e}", file=sys.stderr)
            return 2
    patches += [(f"<patch-texto {i}>", t)
                for i, t in enumerate(args.patch_texto, 1)]
    if not patches:
        p.error("nenhum patch dado (arquivos ou --patch-texto)")

    try:
        if args.fixture or args.fixture_json:
            bruto = args.fixture_json or open(
                args.fixture, encoding="utf-8").read()
            fonte = Fixture(json.loads(bruto))
        elif args.git_tree:
            fonte = GitLocal(args.git_tree, args.main_ref)
        else:
            fonte = Gh(args.repo)
        agora = (parse_data(args.agora) if args.agora
                 else datetime.now(timezone.utc))
        linhas, falhas = avaliar(patches, fonte, agora,
                                 args.max_commits, args.max_horas)
    except (OSError, ValueError, KeyError, RuntimeError) as e:
        print(f"FAIL: fonte ilegivel (fail-closed): {e}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({"main": fonte.main, "linhas": linhas,
                          "falhas": falhas,
                          "resultado": "FAIL" if falhas else "PASS"},
                         ensure_ascii=False, indent=2))
    else:
        print("\n".join(linhas))
        print(f"RESULT {'FAIL' if falhas else 'PASS'} "
              f"{len(patches) - len(set(f.split(':')[0] for f in falhas))}"
              f"/{len(patches)} patches dentro do teto "
              f"{args.max_commits} commits/{args.max_horas:g}h")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
