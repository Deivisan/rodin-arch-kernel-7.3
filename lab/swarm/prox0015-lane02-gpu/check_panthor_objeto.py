#!/usr/bin/env python3
"""Checker fail-closed: objeto Panthor (mt6899/rodin, kernel 7.3).

Regra central: enquanto nao houver compile .o real (log+toolchain+sha256),
binding mt6899 com fonte primaria, firmware CSF identificado e probe HW
com OK do Deivison, o unico estado honesto e TODO/NAO-RODADO, gpu
disabled, HW=0, NAO-FLASHABLE. Qualquer claim alem disso reprova.
Desconhecido (chave extra, tipo errado, enum novo) tambem reprova:
fail-closed, nunca fail-open.
"""
import json
import sys
from pathlib import Path

TOP = {"lane", "kernel", "repo", "soc", "gpu", "driver", "placar",
       "flashable", "hw_touched", "gpu_status", "panvk_66_transfers",
       "objeto", "binding", "firmware_csf", "probe", "gates",
       "fechamento_exige"}
OBJETOS = ["panthor_drv.o", "panthor_device.o", "panthor_fw.o",
           "panthor_gem.o", "panthor_sched.o", "panthor_mmu.o",
           "panthor_devfreq.o"]
PROIBIDOS = ["arm,mali-valhall-csf", "arm,mali-bifrost",
             "mediatek,mt6899-mali", "mediatek,mt6899-gpu"]
GATES = {"compile_o", "dt_binding_check", "dtbs_check", "probe_hw", "qemu"}
# Placar vigente NAO afirmado (sem re-auditoria fechada em HEAD verde):
# 153/190 e REFUTADO, so pode aparecer rotulado como tal. Qualquer numero
# em vigente/atual (153 ou novo inventado, ex. 66/119/5 nao oficial) reprova.
PLACAR_HONESTO = {"vigente": None,
                  "vigente_estado": "NAO_AFIRMADO_SEM_REAUDITORIA_FECHADA",
                  "total": 190, "hw": 0,
                  "refutados": [{"atual": 153, "total": 190,
                                  "rotulo": "REFUTADO_NAO_VIGENTE"}]}


def _is_bool(v):
    return isinstance(v, bool)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _obj_ok(o, nome, erros, rotulo):
    if not isinstance(o, dict) or set(o) != {"nome", "estado", "sha256",
                                             "tamanho_bytes", "toolchain"}:
        erros.append(f"{rotulo}: schema de objeto invalido")
        return
    if o["nome"] != nome:
        erros.append(f"{rotulo}: nome {o['nome']!r} != {nome!r}")
    if o["estado"] != "NAO-RODADO":
        erros.append(f"{rotulo}: estado {o['estado']!r} reivindica compile sem prova")
    for campo in ("sha256", "tamanho_bytes", "toolchain"):
        if o[campo] is not None:
            erros.append(f"{rotulo}: {campo} preenchido sem compile real = claim inventado")


def validate(d):
    erros = []
    if not isinstance(d, dict):
        return ["raiz nao e objeto JSON"]
    if set(d) != TOP:
        erros.append(f"chaves topo divergem: extras={sorted(set(d)-TOP)} "
                     f"faltando={sorted(TOP-set(d))}")
        return erros
    fixos = {"lane": "prox-0015-lane02-gpu", "kernel": "7.3",
             "repo": "Deivisan/rodin-arch-kernel-7.3", "soc": "mt6899-rodin",
             "gpu": "Mali-G720", "driver": "panthor",
             "gpu_status": "disabled"}
    for k, v in fixos.items():
        if d[k] != v:
            erros.append(f"{k}={d[k]!r} != {v!r} (okay/outro alvo reprova)")
    for k in ("flashable", "hw_touched", "panvk_66_transfers"):
        if not _is_bool(d[k]) or d[k] is not False:
            erros.append(f"{k} deve ser false booleano, veio {d[k]!r}")
    p = d["placar"]
    if not isinstance(p, dict) or set(p) != set(PLACAR_HONESTO):
        erros.append(f"placar {p!r}: schema invalido (fail-closed; "
                     "153 como vigente/atual reprova, e refutado)")
    elif p != PLACAR_HONESTO or not _is_int(p["total"]) or not _is_int(p["hw"]):
        if p.get("vigente") == 153 or p.get("atual") == 153:
            erros.append("placar 153/190 e REFUTADO, nao vigente: reprova")
        elif p.get("vigente") is not None:
            erros.append(f"placar vigente {p.get('vigente')!r} inventado/"
                         "nao fechado em re-auditoria: reprova")
        else:
            erros.append(f"placar {p!r} diverge do honesto (vigente nao "
                         "afirmado, 153 so refutado rotulado, HW0): reprova")

    o = d["objeto"]
    if not isinstance(o, dict) or set(o) != {"kconfig_simbolo", "kconfig_estado",
                                            "makefile_estado",
                                            "objetos_esperados_a_confirmar",
                                            "objeto_composto", "nota"}:
        erros.append("objeto: schema invalido")
    else:
        if o["kconfig_simbolo"] != "CONFIG_DRM_PANTHOR":
            erros.append("kconfig_simbolo divergente")
        for k in ("kconfig_estado", "makefile_estado"):
            if o[k] != "TODO_NAO_VERIFICADO_NO_TREE":
                erros.append(f"{k}={o[k]!r} reivindica tree nao conferido")
        lst = o["objetos_esperados_a_confirmar"]
        if not isinstance(lst, list) or len(lst) != len(OBJETOS):
            erros.append("objetos_esperados: lista incompleta/extra")
        else:
            for item, nome in zip(lst, OBJETOS):
                _obj_ok(item, nome, erros, nome)
        _obj_ok(o["objeto_composto"], "panthor.o", erros, "panthor.o")
        if not isinstance(o["nota"], str) or "nenhum .o" not in o["nota"]:
            erros.append("objeto.nota deve declarar que nenhum .o foi compilado")

    b = d["binding"]
    if not isinstance(b, dict) or set(b) != {"compatible_mt6899", "estado",
                                            "compatibles_genericos_proibidos_sem_fonte",
                                            "nota"}:
        erros.append("binding: schema invalido")
    else:
        if b["compatible_mt6899"] is not None:
            erros.append(f"compatible_mt6899={b['compatible_mt6899']!r} sem fonte primaria reprova")
        if b["estado"] != "TODO_SEM_FONTE_PRIMARIA":
            erros.append("binding.estado reivindica fechamento sem fonte")
        if b["compatibles_genericos_proibidos_sem_fonte"] != PROIBIDOS:
            erros.append("lista de compatibles proibidos divergente (remover proibicao reprova)")

    f = d["firmware_csf"]
    if not isinstance(f, dict) or set(f) != {"nome", "estado", "carregado", "nota"}:
        erros.append("firmware_csf: schema invalido")
    else:
        if f["nome"] is not None or f["estado"] != "TODO":
            erros.append("firmware CSF nomeado/fechado sem fonte reprova")
        if not _is_bool(f["carregado"]) or f["carregado"] is not False:
            erros.append("firmware carregado reivindicado sem HW reprova")

    pr = d["probe"]
    if not isinstance(pr, dict) or set(pr) != {"estado", "reivindicavel",
                                              "render_reivindicavel", "nota"}:
        erros.append("probe: schema invalido")
    else:
        if pr["estado"] != "NAO-RODADO":
            erros.append("probe reivindicado sem HW reprova")
        for k in ("reivindicavel", "render_reivindicavel"):
            if not _is_bool(pr[k]) or pr[k] is not False:
                erros.append(f"probe.{k} deve ser false booleano")

    g = d["gates"]
    if not isinstance(g, dict) or set(g) != GATES:
        erros.append("gates: schema invalido")
    else:
        for k in sorted(GATES - {"qemu"}):
            if g[k] != "NAO-RODADO":
                erros.append(f"gate {k}={g[k]!r} reivindica prova nao rodada")
        if g["qemu"] != "NAO-RODADO_sem_Mali_virt_nao_prova_GPU":
            erros.append("qemu nao prova GPU: gate deve declarar isso")

    fe = d["fechamento_exige"]
    if not isinstance(fe, list) or len(fe) != 6 or not all(
            isinstance(x, str) and x for x in fe):
        erros.append("fechamento_exige: 6 exigencias obrigatorias")
    else:
        junto = " ".join(fe).lower()
        for termo in ("sha256", "fonte primaria", "firmware", "ok explicito",
                      "re-auditoria"):
            if termo not in junto:
                erros.append(f"fechamento_exige sem {termo!r} (baixar a barra reprova)")
    return erros


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else Path(__file__).with_name(
        "panthor_objeto.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed: ilegivel reprova
        print(f"FAIL {path}: JSON ilegivel: {exc}")
        return 1
    erros = validate(data)
    if erros:
        for e in erros:
            print(f"FAIL {path}: {e}")
        return 1
    print(f"PASS {path}: Panthor objeto TODO/NAO-RODADO, gpu disabled, "
          f"placar vigente NAO AFIRMADO (153/190 REFUTADO), HW0, "
          f"NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
