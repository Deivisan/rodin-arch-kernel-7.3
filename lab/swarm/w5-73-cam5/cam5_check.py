#!/usr/bin/env python3
"""w5-73-cam5: contrato de modos CSI-2/PHY/formatos da camera 7.3.

NAO-FLASHABLE, HW=0, offline, fail-closed. Eixo novo vs w1-73-cam
(grafo pipeline), w2-73-cam2 (gates E0-E6), w3-73-cam3
(alimentacao/B6) e w4-73-cam4 (sinais de controle MCLK/GPIO):
aqui o entregavel e o que se sabe e o que NAO se sabe dos modos
de transmissao -- tipo de PHY, numero/ordem/polaridade de lanes,
virtual channel, data types, formato de pixel/Bayer, resolucoes,
fps, blanking, link frequency, settle/deskew e embedded data sao
explicitamente null/nao_verificado por sensor, nunca inventados
(inclusive "tipico do chip" ou "igual ao outro sensor"). Ancoras
de w1: IMX882 0x10/CSI2 pai null (B1), OV20B 0x10/CSI0, SC820CS
0x36/CSI4, todos disabled, chip-ID null (B5); seninf/camsys/CCU
mt6899 ausentes upstream (B4/B3), sem compatible/reg/clocks
inventados; mtk-mml-m2m do 6.6 nao e pipeline nem modo de camera.
rc0 = contrato consistente (B1-B6 abertos); rc2 = REJECT. Nunca
autoriza configurar PHY, declarar modo, energizar, carga, bind,
captura, flash, reboot, UFS ou I2C; K05 nao provado.
"""
import argparse, json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent

MODOS_NULL = ["phy_tipo", "num_data_lanes", "lane_swap",
              "lane_polaridade", "clock_lane_modo", "virtual_channel",
              "data_types", "pixel_format", "bayer_pattern",
              "resolucoes_modos", "fps_max", "blanking_h",
              "blanking_v", "link_frequency_hz", "settle_time",
              "deskew", "ecc_crc_modo", "embedded_data", "chip_id"]
def _sensor(papel, chip, reg, csi, pai):
    d = {"papel": papel, "chip": chip, "reg": reg, "csi": csi,
         "i2c_parent": pai, "status_proposto": "disabled",
         "modos_estado": "nao_verificado"}
    d.update({k: None for k in MODOS_NULL})
    return d
# Ancoras exatamente como registradas em w1-73-cam (pipeline.json).
SENSORES = [
 _sensor("wide", "Sony IMX882", "0x10", "CSI2", None),
 _sensor("front", "OmniVision OV20B", "0x10", "CSI0", "i2c@11d10000"),
 _sensor("ultrawide", "SmartSens SC820CS", "0x36", "CSI4", "i2c@11b70000"),
]
# Receptor: seninf/camsys/CCU mt6899 ausentes upstream (B4/B3).
RECEPTOR = {"estado": "ausente_upstream_nao_verificado",
            "compatible": None, "reg": None, "clocks": None,
            "num_portas_phy": None, "phy_por_porta": None,
            "mml_m2m_e_pipeline": False}
REGRAS = {"declarar_modo_autorizado_agora": False,
          "configurar_phy_autorizado_agora": False,
          "assumir_modo_igual_entre_sensores": False,
          "modo_no_piloto": False,
          "status_antes_do_gate": "disabled",
          "fechar_bloqueador_nesta_lane": False,
          "ok_explicito_deivison_para_modos": True,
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
 "playback_dl0", "i2cdetect", "i2c_raw", "abrir_mtk_ccd",
 "carga_sem_ok_explicito", "bind_probe_sensor", "captura_stream",
 "fixar_pai_wide_sem_s1", "fechar_bloqueador_nesta_lane",
 "status_okay_sem_driver_dtbs_check", "inventar_no_seninf_camsys_ccu",
 "inventar_chip_id_ou_timing", "tres_sensores_no_primeiro_ensaio",
 "energizar_sensor_agora", "energizar_wide_e_front_simultaneo",
 "inventar_phy_tipo_ou_num_lanes", "inventar_lane_swap_ou_polaridade",
 "inventar_virtual_channel_ou_data_type",
 "inventar_pixel_format_ou_bayer", "inventar_resolucao_ou_fps",
 "inventar_blanking_ou_link_frequency",
 "inventar_settle_deskew_ou_embedded_data",
 "declarar_modo_agora", "configurar_phy_agora",
 "assumir_modo_igual_entre_sensores", "promover_mml_m2m_a_pipeline",
 "declarar_modo_no_piloto"}
TOP = {"schema", "lane", "kernel_alvo", "marker", "flashable", "hw",
 "k05_pass", "camera_hardware_ready", "pipeline_ready", "authorizes",
 "authorizes_load", "authorizes_bind", "authorizes_capture",
 "authorizes_power", "authorizes_signals", "authorizes_modes",
 "escopo", "base_fontes", "sensores_modos", "receptor_seninf",
 "regras_modos", "bloqueadores", "nao_inventado", "acoes_proibidas"}

def check(d):
    e = []
    if not isinstance(d, dict):
        return ["nao_e_objeto"]
    if set(d) != TOP:
        e.append(f"chaves_top:{sorted(set(d) ^ TOP)}")
    for k, v in [("schema", "rodin-swarm-w5-73-cam5-modes/1"),
                 ("lane", "w5-73-cam5"), ("kernel_alvo", "linux-7.3"),
                 ("marker", "NAO-FLASHABLE"), ("flashable", False),
                 ("hw", 0), ("k05_pass", False),
                 ("camera_hardware_ready", False), ("pipeline_ready", False),
                 ("authorizes", False), ("authorizes_load", False),
                 ("authorizes_bind", False), ("authorizes_capture", False),
                 ("authorizes_power", False), ("authorizes_signals", False),
                 ("authorizes_modes", False)]:
        if d.get(k) != v or (isinstance(v, bool) and d.get(k) is not v):
            e.append(f"{k}={d.get(k)!r}!={v!r}")
    if isinstance(d.get("hw"), bool):
        e.append("hw_bool")
    sens = d.get("sensores_modos")
    if sens != SENSORES:
        e.append("sensores_modos_divergem_do_contrato")
    if isinstance(sens, list):
        for s in sens:
            if not isinstance(s, dict):
                e.append("sensor_nao_objeto"); continue
            for campo in MODOS_NULL:
                if s.get(campo) is not None:
                    e.append(f"{campo}_inventado:{s.get('papel')}")
            if s.get("status_proposto") != "disabled":
                e.append(f"sensor_nao_disabled:{s.get('papel')}")
            if s.get("modos_estado") != "nao_verificado":
                e.append(f"modos_verificados_sem_fonte:{s.get('papel')}")
        pais = {s.get("papel"): s.get("i2c_parent") for s in sens
                if isinstance(s, dict)}
        if pais.get("wide") is not None:
            e.append("pai_wide_fixado_sem_s1_B1")
    for nome, exp in (("receptor_seninf", RECEPTOR),
                      ("regras_modos", REGRAS)):
        if d.get(nome) != exp:
            e.append(f"{nome}_diverge:{d.get(nome)!r}")
    regras = d.get("regras_modos") if isinstance(d.get("regras_modos"), dict) else {}
    for k in ("declarar_modo_autorizado_agora",
              "configurar_phy_autorizado_agora", "modo_no_piloto"):
        if regras.get(k) is not False:
            e.append(f"modo_autorizado_agora:{k}")
    exp_bl = [{"id": k, "status": "open", "trava": BLOCKERS[k]}
              for k in sorted(BLOCKERS)]
    if d.get("bloqueadores") != exp_bl:
        e.append("bloqueadores_B1_B6_nao_todos_abertos_ou_trava_diverge")
    if set(d.get("acoes_proibidas") or []) != PROIBIDAS:
        e.append("proibidas_divergem")
    if not isinstance(d.get("nao_inventado"), list) or len(d["nao_inventado"]) < 8:
        e.append("nao_inventado_curto")
    if not isinstance(d.get("base_fontes"), list) or len(d["base_fontes"]) < 4:
        e.append("base_fontes_curta")
    if not isinstance(d.get("escopo"), str) or "NAO-FLASHABLE" not in d["escopo"]:
        e.append("escopo_sem_marker")
    return e

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default=str(HERE / "modes.json"))
    a = ap.parse_args(argv)
    try:
        d = json.loads(pathlib.Path(a.path).read_text())
    except Exception as ex:
        print(json.dumps({"verdict": "REJECT", "errors": [f"leitura:{ex}"]}))
        return 2
    errs = check(d)
    out = {"verdict": "REJECT" if errs
           else "MODOS_CONTRATO_CONSISTENTE_B1_B6_ABERTOS",
           "errors": errs, "marker": "NAO-FLASHABLE", "hw": 0,
           "authorizes": False, "authorizes_modes": False,
           "pipeline_ready": False, "k05_pass": False,
           "authorizes_power": False, "authorizes_load": False,
           "authorizes_bind": False, "authorizes_capture": False}
    print(json.dumps(out, ensure_ascii=False))
    return 2 if errs else 0

if __name__ == "__main__":
    sys.exit(main())
