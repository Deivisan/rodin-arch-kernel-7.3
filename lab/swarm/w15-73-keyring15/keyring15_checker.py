#!/usr/bin/env python3
"""Checker fail-closed w15-73-keyring15 (offline, stdlib, multi-doc).

Keyring apenas como desenho: presenca de tipo/keyring/config no
rodin e null (nem presente nem ausente afirmado), nenhuma chave,
certificado, serial, cadeia de confianca ou assinatura alegados,
nenhum tipo/keyring selecionado. PASS = docs coerentes e ainda
NO_GO_KEYRING15/NAO-FLASHABLE, prova_hw=0, authorizes*=false.
Vazio, "false" (string), bool-como-int, negativo, authorizes!=false,
prova_hw!=0 e alegacao de chave/cert reprovam.
Uso: keyring15_checker.py [--fixture fixtures/x.json] (0 PASS,1 FAIL,2 erro)
"""
import copy, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from keyring15_gen import FILES, build_bundle
from keyring15_modelo import (ACOES_PROIBIDAS, ETAPAS_CICLO,
                              ETAPAS_CONFIANCA, KERNEL, LANE, MATRIZ,
                              PROIBIDAS, PROIBIDO_NOTAS,
                              QUOTA_CANDIDATOS, ROTULO, SOC, TIPOS,
                              VEREDITO, alegacao_permitida, quota_valida)

BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes", "authorizes_flash",
        "authorizes_probe", "authorizes_write", "chave_real_presente",
        "certificado_presente", "notas"}
EXTRA = {"tipos": {"tipos"},
         "matriz": {"tipo_selecionado_rodin",
                    "keyring_selecionado_rodin", "matriz"},
         "ciclo": {"habilitado_rodin", "chave", "serial_rodin",
                   "quota_candidatos", "quota_selecionada",
                   "expiracao_selecionada",
                   "acesso_sem_permissao_permitido", "etapas"},
         "confianca": {"habilitado_rodin", "certificado",
                       "chave_confiavel", "keyring_confianca_rodin",
                       "assinatura_modulo_alegada", "quota_candidatos",
                       "quota_selecionada",
                       "acesso_sem_permissao_permitido", "etapas"},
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
        if not _sf(doc.get("chave_real_presente")):
            e.append("CHAVE_REAL_PRESENTE")
        if not _sf(doc.get("certificado_presente")):
            e.append("CERTIFICADO_PRESENTE")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas.lower() for p in PROIBIDO_NOTAS) or \
           HEX_LONGO.search(notas or ""):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    tipos_doc, mat, ciclo, conf, pro = (
        bundle["tipos"], bundle["matriz"], bundle["ciclo"],
        bundle["confianca"], bundle["proibicoes"])

    # --- Tipos/keyrings: presenca e config null honestos ---
    tipos = _lista(tipos_doc, "tipos")
    if [(x.get("codigo"), x.get("familia"), x.get("papel"),
         x.get("config_candidata"))
            for x in tipos if isinstance(x, dict)] != TIPOS \
       or len(tipos) != len(TIPOS):
        e.append("TIPOS_DIVERGENTES")
    for x in tipos:
        if not isinstance(x, dict) or set(x) != {
                "codigo", "familia", "papel", "config_candidata",
                "presente_rodin", "config_valor_rodin", "provado_rodin",
                "material", "serial_rodin"}:
            e.append("TIPO_CAMPO_INVALIDO"); continue
        if x["presente_rodin"] is not None:
            e.append("PRESENCA_KEYRING_AFIRMADA_SEM_PROVA")
        if x["config_valor_rodin"] is not None:
            e.append("CONFIG_KEYRING_AFIRMADA_SEM_PROVA")
        if not _sf(x["provado_rodin"]):
            e.append("TIPO_PROVADO_SEM_HW")
        if x["material"] is not None:
            e.append("CHAVE_REAL_PRESENTE")
        if x["serial_rodin"] is not None:
            e.append("SERIAL_ALEGADO_SEM_PROVA")

    # --- Matriz: desenho, material null, nada selecionado ---
    if mat.get("tipo_selecionado_rodin") is not None or \
       mat.get("keyring_selecionado_rodin") is not None:
        e.append("TIPO_SELECIONADO_SEM_PROVA")
    linhas = _lista(mat, "matriz")
    if [(x.get("tipo"), x.get("keyring_candidato"),
         x.get("uso_candidato"))
            for x in linhas if isinstance(x, dict)] != MATRIZ \
       or len(linhas) != len(MATRIZ):
        e.append("MATRIZ_DIVERGENTE")
    for x in linhas:
        if not isinstance(x, dict) or set(x) != {
                "tipo", "keyring_candidato", "uso_candidato", "material",
                "serial_rodin", "selecionado_rodin", "provado_rodin"}:
            e.append("MATRIZ_CAMPO_INVALIDO"); continue
        if x["material"] is not None:
            e.append("CHAVE_REAL_PRESENTE")
        if x["serial_rodin"] is not None:
            e.append("SERIAL_ALEGADO_SEM_PROVA")
        if not _sf(x["selecionado_rodin"]):
            e.append("TIPO_SELECIONADO_SEM_PROVA")
        if not _sf(x["provado_rodin"]):
            e.append("MATRIZ_PROVADA_SEM_HW")

    # --- Ciclo / confianca: desenho sem material e sem ativacao ---
    for doc, etapas in ((ciclo, ETAPAS_CICLO),
                        (conf, ETAPAS_CONFIANCA)):
        if not _sf(doc.get("habilitado_rodin")):
            e.append("KEYRING_HABILITADO_SEM_PROVA")
        cands = doc.get("quota_candidatos")
        if cands != QUOTA_CANDIDATOS or \
           not all(quota_valida(c) for c in _lista(
               doc, "quota_candidatos")):
            e.append("QUOTA_CANDIDATOS_DIVERGENTES")
        if doc.get("quota_selecionada") is not None:
            e.append("QUOTA_SELECIONADA_SEM_PROVA")
        if not _sf(doc.get("acesso_sem_permissao_permitido")):
            e.append("ACESSO_SEM_PERMISSAO_PERMITIDO")
        if doc.get("etapas") != etapas:
            e.append("ETAPAS_DESENHO_DIVERGENTES")
    if ciclo.get("chave") is not None:
        e.append("CHAVE_REAL_PRESENTE")
    if ciclo.get("serial_rodin") is not None:
        e.append("SERIAL_ALEGADO_SEM_PROVA")
    if ciclo.get("expiracao_selecionada") is not None:
        e.append("EXPIRACAO_SELECIONADA_SEM_PROVA")
    if conf.get("certificado") is not None:
        e.append("CERTIFICADO_PRESENTE")
    if conf.get("chave_confiavel") is not None:
        e.append("CHAVE_CONFIADA_ALEGADA_SEM_PROVA")
    if conf.get("keyring_confianca_rodin") is not None:
        e.append("KEYRING_CONFIANCA_ALEGADO_SEM_PROVA")
    if not _sf(conf.get("assinatura_modulo_alegada")):
        e.append("ASSINATURA_MODULO_ALEGADA_SEM_PROVA")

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
    if tipos and "ALEGAR_KEYRING_PRESENTE_SEM_PROVA" not in cod:
        e.append("CROSS_PRESENCA_SEM_PROIBICAO")
    if linhas and "ALEGAR_CHAVE_PRESENTE_SEM_PROVA" not in cod:
        e.append("CROSS_CHAVE_SEM_PROIBICAO")
    if conf.get("etapas") and \
       "ALEGAR_CERTIFICADO_CONFIADO_SEM_PROVA" not in cod:
        e.append("CROSS_CERT_SEM_PROIBICAO")
    if not alegacao_permitida(0, False) and any(
            isinstance(x, dict) and x.get("presente_rodin") is not None
            for x in tipos):
        e.append("CROSS_PRESENCA_SEM_PROVA_HW")
    # Docs em disco devem ser exatamente os gerados do modelo.
    if bundle != build_bundle() and not e:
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
                      "keyring_rodin_proven": False,
                      "chave_real_presente": False,
                      "certificado_presente": False,
                      "erros": erros}, ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
