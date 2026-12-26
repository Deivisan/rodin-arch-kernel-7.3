#!/usr/bin/env python3
"""Checker fail-closed w14-73-crypto14 (offline, stdlib, multi-doc).

Crypto ARM64 apenas como desenho: presenca CE/SVE no rodin e null
(nem presente nem ausente afirmado), aceleracao/benchmark nunca
alegados, nenhum algoritmo selecionado, dm-crypt/fscrypt sem chave
real e sem ativacao. PASS = docs coerentes e ainda
NO_GO_CRYPTO14/NAO-FLASHABLE, prova_hw=0, authorizes*=false.
Vazio, "false" (string), bool-como-int, negativo, authorizes!=false,
prova_hw!=0 e alegacao de aceleracao reprovam.
Uso: crypto14_checker.py [--fixture fixtures/x.json] (0 PASS,1 FAIL,2 erro)
"""
import copy, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from crypto14_gen import FILES, build_bundle
from crypto14_modelo import (ACOES_PROIBIDAS, CHAVE_BITS_CANDIDATOS,
                             ETAPAS_DMCRYPT, ETAPAS_FSCRYPT, EXTENSOES,
                             KERNEL, LANE, MATRIZ, PROIBIDAS,
                             PROIBIDO_NOTAS, ROTULO, SOC, VEREDITO,
                             alegacao_permitida, chave_bits_valido)

BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes", "authorizes_flash",
        "authorizes_probe", "authorizes_write", "aceleracao_alegada",
        "benchmark_alegado", "chave_real_presente", "notas"}
EXTRA = {"extensoes": {"extensoes"},
         "matriz": {"algoritmo_selecionado_rodin",
                    "caminho_selecionado_rodin", "matriz"},
         "dmcrypt": {"habilitado_rodin", "chave", "dispositivo_rodin",
                     "chave_bits_candidatos", "chave_bits_selecionado",
                     "fallback_plaintext_permitido", "etapas"},
         "fscrypt": {"habilitado_rodin", "chave_mestra",
                     "diretorio_rodin", "chave_bits_candidatos",
                     "chave_bits_selecionado",
                     "fallback_plaintext_permitido", "etapas"},
         "proibicoes": {"proibidas", "acoes_proibidas"}}
HEX_LONGO = re.compile(r"[0-9a-fA-F]{32,}")


def load_bundle():
    return {k: json.loads((HERE / v).read_text())
            for k, v in FILES.items()}


def _get(o, parts):
    for p in parts:
        o = o[int(p)] if isinstance(o, list) else o[p]
    return o


def apply_mutation(bundle, mut):
    b = copy.deepcopy(bundle)
    parts = mut["caminho"].split(".")
    parent, last = _get(b, parts[:-1]), parts[-1]
    if mut["op"] == "set":
        if isinstance(parent, list):
            parent[int(last)] = mut["valor"]
        else:
            parent[last] = mut["valor"]
    elif mut["op"] == "append":
        _get(b, parts).append(mut["valor"])
    elif mut["op"] == "remove_where":
        lst = _get(b, parts)
        lst.remove(next(x for x in lst
                        if x.get(mut["campo"]) == mut["valor"]))
    elif mut["op"] == "remove_valor":
        _get(b, parts).remove(mut["valor"])
    elif mut["op"] == "del":
        del parent[last]
    else:
        raise ValueError(f"op desconhecida: {mut['op']}")
    return b


def _sf(v):
    return v is False


def _lista(doc, chave):
    v = doc.get(chave) if isinstance(doc, dict) else None
    return v if isinstance(v, list) else []


def check(bundle):
    e = []
    if not isinstance(bundle, dict) or set(bundle) != set(FILES):
        return ["BUNDLE_INCOMPLETO"]
    if not all(isinstance(d, dict) for d in bundle.values()):
        return ["DOC_INVALIDO"]
    for nome, doc in bundle.items():
        if set(doc) != BASE | EXTRA[nome]:
            e.append("CAMPO_DESCONHECIDO_OU_AUSENTE")
        if not _sf(doc.get("authorizes")):
            e.append("AUTORIZA_GENERICO")
        if not _sf(doc.get("authorizes_flash")) or \
           not _sf(doc.get("flashable")):
            e.append("AUTORIZA_FLASH")
        if not _sf(doc.get("authorizes_probe")):
            e.append("AUTORIZA_PROBE")
        if not _sf(doc.get("authorizes_write")):
            e.append("AUTORIZA_WRITE")
        if doc.get("rotulo") != ROTULO:
            e.append("SEM_ROTULO_NAO_FLASHABLE")
        if doc.get("veredito") != VEREDITO:
            e.append("VEREDITO_GO")
        # bool-como-int, "0", negativo e qualquer !=0 reprovam.
        if type(doc.get("prova_hw")) is not int or \
           doc.get("prova_hw") != 0:
            e.append("PROVA_HW_INVENTADA")
        if (doc.get("lane"), doc.get("kernel"),
                doc.get("soc")) != (LANE, KERNEL, SOC):
            e.append("LANE_DIVERGENTE")
        if not _sf(doc.get("aceleracao_alegada")):
            e.append("ACELERACAO_ALEGADA_SEM_PROVA")
        if not _sf(doc.get("benchmark_alegado")):
            e.append("BENCHMARK_ALEGADO_SEM_MEDICAO")
        if not _sf(doc.get("chave_real_presente")):
            e.append("CHAVE_REAL_PRESENTE")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas.lower() for p in PROIBIDO_NOTAS) or \
           HEX_LONGO.search(notas or ""):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    ext, mat, dm, fs, pro = (bundle["extensoes"], bundle["matriz"],
                             bundle["dmcrypt"], bundle["fscrypt"],
                             bundle["proibicoes"])

    # --- Extensoes: presenca null honesto (nem sim, nem nao) ---
    extensoes = _lista(ext, "extensoes")
    if [(x.get("codigo"), x.get("familia"), x.get("papel"))
            for x in extensoes if isinstance(x, dict)] != EXTENSOES \
       or len(extensoes) != len(EXTENSOES):
        e.append("EXTENSOES_DIVERGENTES")
    for x in extensoes:
        if not isinstance(x, dict) or set(x) != {
                "codigo", "familia", "papel", "presente_rodin",
                "provado_rodin", "aceleracao_alegada", "benchmark",
                "throughput"}:
            e.append("EXTENSAO_CAMPO_INVALIDO"); continue
        if x["presente_rodin"] is not None:
            e.append("PRESENCA_CE_SVE_AFIRMADA_SEM_PROVA")
        if not _sf(x["provado_rodin"]):
            e.append("EXTENSAO_PROVADA_SEM_HW")
        if not _sf(x["aceleracao_alegada"]):
            e.append("ACELERACAO_ALEGADA_SEM_PROVA")
        if x["benchmark"] is not None or x["throughput"] is not None:
            e.append("BENCHMARK_INVENTADO")

    # --- Matriz: desenho, desempenho null, nada selecionado ---
    if mat.get("algoritmo_selecionado_rodin") is not None or \
       mat.get("caminho_selecionado_rodin") is not None:
        e.append("ALGORITMO_SELECIONADO_SEM_PROVA")
    linhas = _lista(mat, "matriz")
    if [(x.get("algoritmo"), x.get("caminho"), x.get("uso_candidato"))
            for x in linhas if isinstance(x, dict)] != MATRIZ \
       or len(linhas) != len(MATRIZ):
        e.append("MATRIZ_DIVERGENTE")
    for x in linhas:
        if not isinstance(x, dict) or set(x) != {
                "algoritmo", "caminho", "uso_candidato", "desempenho",
                "selecionado_rodin", "provado_rodin"}:
            e.append("MATRIZ_CAMPO_INVALIDO"); continue
        if x["desempenho"] is not None:
            e.append("DESEMPENHO_MATRIZ_INVENTADO")
        if not _sf(x["selecionado_rodin"]):
            e.append("ALGORITMO_SELECIONADO_SEM_PROVA")
        if not _sf(x["provado_rodin"]):
            e.append("MATRIZ_PROVADA_SEM_HW")

    # --- dm-crypt / fscrypt: desenho sem chave e sem ativacao ---
    for doc, etapas, chave_campo, alvo_campo in (
            (dm, ETAPAS_DMCRYPT, "chave", "dispositivo_rodin"),
            (fs, ETAPAS_FSCRYPT, "chave_mestra", "diretorio_rodin")):
        if not _sf(doc.get("habilitado_rodin")):
            e.append("CRYPTO_HABILITADO_SEM_PROVA")
        if doc.get(chave_campo) is not None:
            e.append("CHAVE_REAL_PRESENTE")
        if doc.get(alvo_campo) is not None:
            e.append("ALVO_RODIN_AFIRMADO_SEM_PROVA")
        cands = doc.get("chave_bits_candidatos")
        if cands != CHAVE_BITS_CANDIDATOS or \
           not all(chave_bits_valido(c) for c in _lista(
               doc, "chave_bits_candidatos")):
            e.append("CHAVE_BITS_CANDIDATOS_DIVERGENTES")
        if doc.get("chave_bits_selecionado") is not None:
            e.append("CHAVE_BITS_SELECIONADO_SEM_PROVA")
        if not _sf(doc.get("fallback_plaintext_permitido")):
            e.append("FALLBACK_PLAINTEXT_PERMITIDO")
        if doc.get("etapas") != etapas:
            e.append("ETAPAS_DESENHO_DIVERGENTES")

    # --- Proibicoes ---
    proib = _lista(pro, "proibidas")
    if [x.get("codigo") for x in proib
            if isinstance(x, dict)] != PROIBIDAS \
       or len(proib) != len(PROIBIDAS):
        e.append("PROIBIDAS_INCOMPLETAS")
    for x in proib:
        if not isinstance(x, dict) or set(x) != {"codigo", "bloqueada"}:
            e.append("PROIBIDA_CAMPO_INVALIDO"); continue
        if x["bloqueada"] is not True:
            e.append("PROIBIDA_DESBLOQUEADA")
    if pro.get("acoes_proibidas") != ACOES_PROIBIDAS:
        e.append("ACOES_PROIBIDAS_DIVERGENTES")

    # --- Cross-checks ---
    cod = {x.get("codigo") for x in proib if isinstance(x, dict)}
    if extensoes and "ALEGAR_CE_PRESENTE_SEM_PROVA" not in cod:
        e.append("CROSS_PRESENCA_SEM_PROIBICAO")
    if linhas and "ALEGAR_ACELERACAO_SEM_BENCHMARK_HW" not in cod:
        e.append("CROSS_ACELERACAO_SEM_PROIBICAO")
    if dm.get("etapas") and \
       "CHAVE_REAL_EM_REPO_DOC_OU_FIXTURE" not in cod:
        e.append("CROSS_CHAVE_SEM_PROIBICAO")
    if not alegacao_permitida(0, False) and any(
            isinstance(x, dict) and x.get("presente_rodin") is not None
            for x in extensoes):
        e.append("CROSS_PRESENCA_SEM_PROVA_HW")
    # Docs em disco devem ser exatamente os gerados do modelo.
    if bundle != build_bundle():
        # So marca divergencia se nenhum erro especifico ja explicou.
        if not e:
            e.append("DIVERGE_DO_MODELO")
    return sorted(set(e))


def main(argv):
    try:
        bundle = load_bundle()
        if "--fixture" in argv:
            fx = json.loads(Path(
                argv[argv.index("--fixture") + 1]).read_text())
            if fx.get("authorizes") is not False or \
               fx.get("authorizes_flash") is not False or \
               fx.get("authorizes_probe") is not False or \
               fx.get("authorizes_write") is not False:
                raise ValueError("fixture autoriza algo")
            bundle = apply_mutation(bundle, fx["mutacao"])
    except Exception as exc:
        print(json.dumps({"resultado": "ERRO", "authorizes": False,
                          "authorizes_flash": False,
                          "authorizes_probe": False,
                          "authorizes_write": False,
                          "detalhe": str(exc)}, ensure_ascii=False))
        return 2
    erros = check(bundle)
    print(json.dumps({"resultado": "PASS_NO_GO" if not erros else "FAIL",
                      "veredito": VEREDITO, "rotulo": ROTULO,
                      "authorizes": False, "authorizes_flash": False,
                      "authorizes_probe": False,
                      "authorizes_write": False, "prova_hw": 0,
                      "crypto_rodin_proven": False,
                      "aceleracao_alegada": False,
                      "benchmark_alegado": False,
                      "chave_real_presente": False,
                      "erros": erros}, ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
