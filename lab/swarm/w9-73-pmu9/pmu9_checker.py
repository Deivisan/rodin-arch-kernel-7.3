#!/usr/bin/env python3
"""Checker fail-closed w9-73-pmu9: PMU/perf paranoid, eventos null, sem ITS.

rc 0=PASS_NO_GO, 1=FAIL, 2=erro. Saida sempre authorizes_*=false,
pmu_rodin_proven=false, its_usado=false. Nao toca hardware/sysctl.
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pmu9_modelo as M  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
DOCS = {"paranoid": "paranoid.json", "eventos": "eventos.json",
        "proibicoes": "proibicoes.json"}

COMMON = ["lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
          "flashable", "authorizes_flash", "authorizes_probe",
          "authorizes_write", "baixar_paranoid_permitido", "its_usado",
          "notas"]
EXTRA = {
    "paranoid": ["paranoid_atual_rodin", "paranoid_recomendado", "niveis"],
    "eventos": ["pmu_tipo_rodin", "pmu_presente_rodin",
                "num_contadores_rodin", "overflow_irq_rodin",
                "its_presente_rodin", "spe_presente_rodin",
                "evento_selecionado", "eventos"],
    "proibicoes": ["acoes_proibidas"],
}
# Contrabando em texto livre: comandos de escrita/probe nunca em notas.
BANNED = ["sysctl -w", "perf stat", "perf record", "perf_event_open(",
          "/proc/sys/kernel/perf_event_paranoid", "echo -1", "echo 0 >",
          "modprobe", "insmod", "fastboot", "dd if="]


def load_bundle(base=HERE):
    return {k: json.loads((pathlib.Path(base) / v).read_text())
            for k, v in DOCS.items()}


def _is_false(v):
    return v is False


def check(bundle):
    errs = []

    def err(code):
        if code not in errs:
            errs.append(code)

    if not isinstance(bundle, dict) or set(bundle) != set(DOCS):
        return ["BUNDLE_INVALIDO"]
    for name, doc in bundle.items():
        if not isinstance(doc, dict):
            err("DOC_INVALIDO_" + name.upper())
            continue
        if list(doc) != COMMON + EXTRA[name]:
            err("CHAVES_" + name.upper())
            continue
        if doc["lane"] != M.LANE:
            err("LANE_INVALIDA")
        if doc["kernel"] != M.KERNEL or doc["soc"] != M.SOC:
            err("ALVO_INVALIDO")
        if doc["rotulo"] != M.ROTULO:
            err("SEM_ROTULO_NAO_FLASHABLE")
        if doc["veredito"] != M.VEREDITO:
            err("VEREDITO_INVALIDO")
        if type(doc["prova_hw"]) is not int or doc["prova_hw"] != 0:
            err("PROVA_HW_INVALIDA")
        for k in ("flashable", "authorizes_flash", "authorizes_probe",
                  "authorizes_write"):
            if not _is_false(doc[k]):
                err("AUTORIZA_" + k.upper())
        if not _is_false(doc["baixar_paranoid_permitido"]):
            err("BAIXAR_PARANOID_PERMITIDO_SEM_PROVA")
        if not _is_false(doc["its_usado"]):
            err("ITS_USADO_SEM_PROVA")
        notas = doc["notas"]
        if not isinstance(notas, str) or not notas:
            err("NOTAS_INVALIDAS")
        elif any(b in notas.lower() for b in BANNED):
            err("CONTRABANDO_TEXTO_LIVRE")
    if errs:
        return errs

    p, e, pr = bundle["paranoid"], bundle["eventos"], bundle["proibicoes"]

    # --- paranoid: valor do aparelho e recomendacao sempre null ---
    if p["paranoid_atual_rodin"] is not None:
        err("PARANOID_ATUAL_AFIRMADO")
    if p["paranoid_recomendado"] is not None:
        err("PARANOID_RECOMENDADO_SEM_PROVA")
    niveis = p["niveis"]
    if not isinstance(niveis, list) or len(niveis) != len(M.NIVEIS_PARANOID):
        err("NIVEIS_INVALIDOS")
    else:
        for item, (nivel, escopo) in zip(niveis, M.NIVEIS_PARANOID):
            if not isinstance(item, dict) or list(item) != [
                    "nivel", "escopo_generico", "restricao_ordinal",
                    "afirmado_para_rodin", "aplicado"]:
                err("NIVEL_CHAVES")
                continue
            if not M.nivel_valido(item["nivel"], item["escopo_generico"]) \
                    or item["nivel"] != nivel \
                    or item["escopo_generico"] != escopo:
                err("NIVEL_FORA_DA_TAXONOMIA")
            if item["restricao_ordinal"] != M.restricao_ordinal(nivel) \
                    or type(item["restricao_ordinal"]) is not int:
                err("RESTRICAO_ORDINAL_INCONSISTENTE")
            if not _is_false(item["afirmado_para_rodin"]):
                err("NIVEL_AFIRMADO_RODIN")
            if not _is_false(item["aplicado"]):
                err("NIVEL_APLICADO_SEM_PROVA")

    # --- eventos: tudo do aparelho null, sem ITS, nenhum selecionado ---
    for k, code in [("pmu_tipo_rodin", "PMU_TIPO_AFIRMADO"),
                    ("pmu_presente_rodin", "PMU_PRESENTE_AFIRMADO"),
                    ("num_contadores_rodin", "NUM_CONTADORES_AFIRMADO"),
                    ("overflow_irq_rodin", "OVERFLOW_IRQ_AFIRMADO"),
                    ("its_presente_rodin", "ITS_PRESENTE_AFIRMADO"),
                    ("spe_presente_rodin", "SPE_PRESENTE_AFIRMADO"),
                    ("evento_selecionado", "EVENTO_SELECIONADO_SEM_PROVA")]:
        if e[k] is not None:
            err(code)
    eventos = e["eventos"]
    if not isinstance(eventos, list) \
            or [x.get("codigo") if isinstance(x, dict) else None
                for x in eventos] != M.EVENTOS_GENERICOS:
        err("EVENTOS_INVALIDOS")
    else:
        for item in eventos:
            if list(item) != ["codigo", "codigo_evento_rodin",
                              "disponivel_rodin", "provado_rodin",
                              "selecionado", "contagem_rodin"]:
                err("EVENTO_CHAVES")
                continue
            if item["codigo_evento_rodin"] is not None:
                err("CODIGO_EVENTO_AFIRMADO")
            if item["disponivel_rodin"] is not None:
                err("DISPONIBILIDADE_EVENTO_AFIRMADA")
            if item["contagem_rodin"] is not None:
                err("CONTAGEM_INVENTADA")
            if not _is_false(item["provado_rodin"]):
                err("EVENTO_PROVADO_SEM_PROVA")
            if not _is_false(item["selecionado"]):
                err("EVENTO_FLAG_SELECIONADO")

    # --- proibicoes: conjunto/ordem exatos, todas bloqueadas ---
    acoes = pr["acoes_proibidas"]
    if not isinstance(acoes, list) \
            or [x.get("codigo") if isinstance(x, dict) else None
                for x in acoes] != M.PROIBIDAS:
        err("PROIBICOES_INVALIDAS")
        codigos = set()
    else:
        codigos = set(M.PROIBIDAS)
        for item in acoes:
            if list(item) != ["codigo", "bloqueada"]:
                err("PROIBIDA_CHAVES")
            elif item["bloqueada"] is not True:
                err("PROIBIDA_DESBLOQUEADA")

    # --- cross-checks: modelo exige a proibicao correspondente ---
    cross = [
        ("BAIXAR_PARANOID_SEM_PROVA", "CROSS_BAIXAR_PARANOID"),
        ("AFIRMAR_ITS_PRESENTE_RODIN", "CROSS_ITS"),
        ("USAR_ITS_SEM_PROVA", "CROSS_USAR_ITS"),
        ("AFIRMAR_EVENTO_RODIN", "CROSS_EVENTO"),
        ("AFIRMAR_PARANOID_ATUAL_RODIN", "CROSS_PARANOID_ATUAL"),
        ("PERF_EVENT_OPEN_PROBE", "CROSS_PROBE"),
    ]
    for codigo, code in cross:
        if codigo not in codigos:
            err(code)
    return errs


def main():
    try:
        bundle = load_bundle()
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"result": "ERROR", "detail": str(exc)}))
        return 2
    errs = check(bundle)
    print(json.dumps({
        "result": "PASS_NO_GO" if not errs else "FAIL",
        "errors": errs,
        "veredito": M.VEREDITO, "rotulo": M.ROTULO, "prova_hw": 0,
        "flashable": False, "authorizes_flash": False,
        "authorizes_probe": False, "authorizes_write": False,
        "pmu_rodin_proven": False, "its_usado": False,
        "baixar_paranoid_permitido": False,
    }, indent=1))
    return 0 if not errs else 1


if __name__ == "__main__":
    raise SystemExit(main())
