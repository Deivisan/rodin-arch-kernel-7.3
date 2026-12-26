#!/usr/bin/env python3
"""w3-73-cam3: contrato de alimentacao da camera 7.3 (foco B6).

NAO-FLASHABLE, HW=0, offline, fail-closed. Complementa w1-73-cam
(grafo pipeline, supplies por sensor) e w2-73-cam2 (gates E0-E6,
piloto unico sem flash/AF) sem refaze-las: aqui o entregavel e o
que se sabe e o que NAO se sabe da alimentacao -- trilhos por
sensor, WL2866D compartilhado wide/front (B6) e tudo o mais
(tensao, corrente, regulador por trilho, ordem e tempos de
power-up/down) explicitamente null, nunca inventado. A relacao do
ultrawide com o WL2866D nao esta registrada: nao assumir nem
compartilhado nem independente. rc0 = contrato consistente
(B1-B6 abertos); rc2 = REJECT. Nunca autoriza energizar, carga,
bind, captura, flash, reboot, UFS ou I2C; K05 nao provado.
"""
import argparse, json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent

# Supplies exatamente como registrados em w1-73-cam (pipeline.json).
SENSORES = [
 {"papel": "wide", "chip": "Sony IMX882", "status_proposto": "disabled",
  "supplies": ["avdd1", "avdd", "dvdd", "afvdd", "dovdd"],
  "ordem_power_up": None, "ordem_power_down": None,
  "tempos_power_up": None, "tempos_power_down": None},
 {"papel": "front", "chip": "OmniVision OV20B", "status_proposto": "disabled",
  "supplies": ["avdd1", "avdd", "dvdd", "dovdd"],
  "ordem_power_up": None, "ordem_power_down": None,
  "tempos_power_up": None, "tempos_power_down": None},
 {"papel": "ultrawide", "chip": "SmartSens SC820CS",
  "status_proposto": "disabled",
  "supplies": ["avdd1", "avdd", "dvdd", "dovdd"],
  "ordem_power_up": None, "ordem_power_down": None,
  "tempos_power_up": None, "tempos_power_down": None},
]
# Consumidores derivados dos supplies acima; afvdd so existe no wide.
TRILHOS = [
 {"id": t, "consumidores": c, "tensao_v": None, "corrente_max_a": None,
  "regulador_fonte": None, "estado": "nao_verificado"}
 for t, c in [("avdd1", ["wide", "front", "ultrawide"]),
              ("avdd", ["wide", "front", "ultrawide"]),
              ("dvdd", ["wide", "front", "ultrawide"]),
              ("afvdd", ["wide"]),
              ("dovdd", ["wide", "front", "ultrawide"])]]
WL2866D = {"compartilhado_entre": ["wide", "front"],
           "trilho_atribuido": None,
           "relacao_ultrawide": None,
           "energizacao_simultanea_wide_front_permitida": False,
           "regra_de_uso_conhecida": None,
           "bloqueador": "B6", "status": "open"}
VCM = {"compatible": "mediatek,main_vcm", "reg": "0x0c",
       "estado": "no_separado_disabled", "alimentacao": None,
       "mover_no_piloto": False, "relacao_com_afvdd": None}
REGRAS = {"sensores_energizados_autorizados_agora": 0,
          "teto_futuro_piloto_sensores_simultaneos": 1,
          "wide_e_front_simultaneos": False,
          "tres_sensores_simultaneos": False,
          "flash_no_piloto": False, "af_vcm_no_piloto": False,
          "status_antes_do_gate": "disabled",
          "fechar_b6_nesta_lane": False,
          "ok_explicito_deivison_para_energizar": True,
          "revisao_humana_obrigatoria": True}
BLOCKERS = {
 "B1": "pai I2C do wide; fragmento wide sem pai fixado",
 "B2": "kit pareado/CRC; carga",
 "B3": "CCD/CCU; pipeline completo",
 "B4": "sem seninf/camsys/CCU upstream mt6899 ISP8; binding de sensor nao da pipeline",
 "B5": "chip-ID/timings sem fonte; identidade eletrica",
 "B6": "WL2866D compartilhado wide/front; energizar simultaneo",
}
PROIBIDAS = {"flash", "reboot", "troca_de_slot", "escrita_ufs", "escrita_gpt",
 "playback_dl0", "i2cdetect", "i2c_raw", "ler_eeprom_calibracao",
 "abrir_mtk_ccd", "carga_sem_ok_explicito", "bind_probe_sensor",
 "captura_stream", "fixar_pai_wide_sem_s1", "fechar_b1_nesta_lane",
 "status_okay_sem_driver_dtbs_check", "inventar_no_seninf_camsys_ccu",
 "inventar_chip_id_ou_timing", "tres_sensores_no_primeiro_ensaio",
 "ativar_flash_no_piloto", "mover_af_no_piloto",
 "energizar_sensor_agora", "energizar_wide_e_front_simultaneo",
 "inventar_tensao_ou_corrente_de_trilho", "inventar_ordem_power_up_down",
 "inventar_tempos_power_up_down", "atribuir_wl2866d_a_trilho_sem_fonte",
 "assumir_ultrawide_independente_do_wl2866d",
 "assumir_ultrawide_compartilha_wl2866d",
 "ligar_afvdd_ou_vcm_sem_revisao", "fechar_b6_nesta_lane"}
TOP = {"schema", "lane", "kernel_alvo", "marker", "flashable", "hw",
 "k05_pass", "camera_hardware_ready", "pipeline_ready", "authorizes_load",
 "authorizes_bind", "authorizes_capture", "authorizes_power", "escopo",
 "base_fontes", "sensores_alimentacao", "trilhos", "wl2866d", "vcm",
 "regras_energizacao", "bloqueadores", "nao_inventado", "acoes_proibidas"}

def check(d):
    e = []
    if not isinstance(d, dict):
        return ["nao_e_objeto"]
    if set(d) != TOP:
        e.append(f"chaves_top:{sorted(set(d) ^ TOP)}")
    for k, v in [("schema", "rodin-swarm-w3-73-cam3-power/1"),
                 ("lane", "w3-73-cam3"), ("kernel_alvo", "linux-7.3"),
                 ("marker", "NAO-FLASHABLE"), ("flashable", False),
                 ("hw", 0), ("k05_pass", False),
                 ("camera_hardware_ready", False), ("pipeline_ready", False),
                 ("authorizes_load", False), ("authorizes_bind", False),
                 ("authorizes_capture", False), ("authorizes_power", False)]:
        if d.get(k) != v or (isinstance(v, bool) and d.get(k) is not v):
            e.append(f"{k}={d.get(k)!r}!={v!r}")
    # Sensores: igualdade exata + semantica anti-invencao explicita.
    sens = d.get("sensores_alimentacao")
    if sens != SENSORES:
        e.append("sensores_alimentacao_divergem_do_contrato")
    if isinstance(sens, list):
        for s in sens:
            if not isinstance(s, dict):
                e.append("sensor_nao_objeto"); continue
            for campo in ("ordem_power_up", "ordem_power_down",
                          "tempos_power_up", "tempos_power_down"):
                if s.get(campo) is not None:
                    e.append(f"{campo}_inventado:{s.get('papel')}")
            if s.get("status_proposto") != "disabled":
                e.append(f"sensor_nao_disabled:{s.get('papel')}")
            # afvdd e exclusivo do wide no registro w1; front/ultrawide nao.
            if s.get("papel") in ("front", "ultrawide") and \
                    "afvdd" in (s.get("supplies") or []):
                e.append(f"afvdd_fora_do_wide:{s.get('papel')}")
    # Trilhos: igualdade exata + consumidores derivados dos supplies.
    trilhos = d.get("trilhos")
    if trilhos != TRILHOS:
        e.append("trilhos_divergem_do_contrato")
    if isinstance(trilhos, list) and isinstance(sens, list):
        for t in trilhos:
            if not isinstance(t, dict):
                e.append("trilho_nao_objeto"); continue
            derivados = [s.get("papel") for s in sens
                         if isinstance(s, dict)
                         and t.get("id") in (s.get("supplies") or [])]
            if t.get("consumidores") != derivados:
                e.append(f"consumidores_inconsistentes:{t.get('id')}")
            for campo in ("tensao_v", "corrente_max_a", "regulador_fonte"):
                if t.get(campo) is not None:
                    e.append(f"{campo}_inventado:{t.get('id')}")
    # WL2866D (B6): compartilhado wide/front, trilho e ultrawide null.
    if d.get("wl2866d") != WL2866D:
        e.append(f"wl2866d_diverge:{d.get('wl2866d')!r}")
    wl = d.get("wl2866d") if isinstance(d.get("wl2866d"), dict) else {}
    if wl.get("energizacao_simultanea_wide_front_permitida") is not False:
        e.append("wide_front_simultaneo_permitido")
    if wl.get("trilho_atribuido") is not None:
        e.append("wl2866d_atribuido_a_trilho_sem_fonte")
    if wl.get("relacao_ultrawide") is not None:
        e.append("relacao_ultrawide_wl2866d_assumida_sem_fonte")
    if d.get("vcm") != VCM:
        e.append(f"vcm_diverge:{d.get('vcm')!r}")
    if d.get("regras_energizacao") != REGRAS:
        e.append(f"regras_energizacao_divergem:{d.get('regras_energizacao')!r}")
    regras = d.get("regras_energizacao") \
        if isinstance(d.get("regras_energizacao"), dict) else {}
    if regras.get("sensores_energizados_autorizados_agora") != 0:
        e.append("energizacao_autorizada_agora")
    # Bloqueadores B1-B6 todos abertos; fechar B6 aqui nao vale.
    exp_bl = [{"id": k, "status": "open", "trava": BLOCKERS[k]}
              for k in sorted(BLOCKERS)]
    if d.get("bloqueadores") != exp_bl:
        e.append("bloqueadores_B1_B6_nao_todos_abertos_ou_trava_diverge")
    if set(d.get("acoes_proibidas") or []) != PROIBIDAS:
        e.append("proibidas_divergem")
    if not isinstance(d.get("nao_inventado"), list) \
            or len(d["nao_inventado"]) < 8:
        e.append("nao_inventado_curto")
    if not isinstance(d.get("base_fontes"), list) or len(d["base_fontes"]) < 3:
        e.append("base_fontes_curta")
    if not isinstance(d.get("escopo"), str) or "NAO-FLASHABLE" not in d["escopo"]:
        e.append("escopo_sem_marker")
    return e

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default=str(HERE / "power.json"))
    a = ap.parse_args(argv)
    try:
        d = json.loads(pathlib.Path(a.path).read_text())
    except Exception as ex:
        print(json.dumps({"verdict": "REJECT", "errors": [f"leitura:{ex}"]}))
        return 2
    errs = check(d)
    out = {"verdict": "REJECT" if errs
           else "ALIMENTACAO_CONTRATO_CONSISTENTE_B6_ABERTO",
           "errors": errs, "marker": "NAO-FLASHABLE", "hw": 0,
           "sensores_energizados_autorizados_agora": 0,
           "wide_front_simultaneos": False, "pipeline_ready": False,
           "k05_pass": False, "authorizes_power": False,
           "authorizes_load": False, "authorizes_bind": False,
           "authorizes_capture": False}
    print(json.dumps(out, ensure_ascii=False))
    return 2 if errs else 0

if __name__ == "__main__":
    sys.exit(main())
