#!/usr/bin/env python3
"""w6-73-cam6: contrato de buffers/DMA/IOMMU/fences da camera 7.3.

NAO-FLASHABLE, HW=0, offline, fail-closed. Eixo novo vs w1-73-cam
(grafo pipeline), w2-73-cam2 (gates E0-E6), w3-73-cam3
(alimentacao/B6), w4-73-cam4 (sinais de controle MCLK/GPIO) e
w5-73-cam5 (modos CSI-2/PHY/formatos): aqui o entregavel e o que se
sabe e o que NAO se sabe da memoria pos-sensor/pre-userspace --
numero/tamanho/stride/alinhamento de buffers, heap dma-buf,
coerencia de cache, dominio IOMMU, endereco DMA, protecao, pool
reservado, metadados 3A, fonte de timestamp e tipo de fence sao
explicitamente null/nao_verificado por sensor, nunca inventados
(inclusive "tipico", "igual ao outro sensor" ou zero-copy assumido).
Ancoras de w1: IMX882 0x10/CSI2 pai null (B1), OV20B 0x10/CSI0,
SC820CS 0x36/CSI4, todos disabled, chip-ID null (B5);
camsys/ISP/CCU mt6899 ausentes upstream (B4/B3), sem
compatible/reg/clocks/IOMMU inventados; buffer do mtk-mml-m2m do
6.6 nao e buffer de camera nem pipeline. rc0 = contrato consistente
(B1-B6 abertos); rc2 = REJECT. Nunca autoriza alocar/mapear/
compartilhar buffer, energizar, carga, bind, captura, flash,
reboot, UFS ou I2C; K05 nao provado.
"""
import argparse, json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent

BUFFERS_NULL = ["num_buffers", "tamanho_buffer_bytes", "stride_bytes",
                "alinhamento_bytes", "heap_dma_buf", "cache_coerencia",
                "iommu_domain", "endereco_dma", "protecao_memoria",
                "pool_reservado", "metadados_3a_formato",
                "timestamp_fonte", "fence_tipo", "chip_id"]
def _sensor(papel, chip, reg, csi, pai):
    d = {"papel": papel, "chip": chip, "reg": reg, "csi": csi,
         "i2c_parent": pai, "status_proposto": "disabled",
         "buffers_estado": "nao_verificado"}
    d.update({k: None for k in BUFFERS_NULL})
    return d
# Ancoras exatamente como registradas em w1-73-cam (pipeline.json).
SENSORES = [
 _sensor("wide", "Sony IMX882", "0x10", "CSI2", None),
 _sensor("front", "OmniVision OV20B", "0x10", "CSI0", "i2c@11d10000"),
 _sensor("ultrawide", "SmartSens SC820CS", "0x36", "CSI4", "i2c@11b70000"),
]
# Memoria: camsys/ISP/CCU mt6899 ausentes upstream (B4/B3).
MEMORIA = {"estado": "ausente_upstream_nao_verificado",
           "compatible": None, "reg": None, "clocks": None,
           "iommu_compatible": None, "num_dominios_iommu": None,
           "pool_global": None, "mml_m2m_e_pipeline": False,
           "mml_buffer_e_buffer_camera": False}
REGRAS = {"alocar_buffer_autorizado_agora": False,
          "mapear_dma_autorizado_agora": False,
          "compartilhar_dma_buf_autorizado_agora": False,
          "assumir_buffer_igual_entre_sensores": False,
          "zero_copy_assumido": False,
          "buffer_no_piloto": False,
          "status_antes_do_gate": "disabled",
          "fechar_bloqueador_nesta_lane": False,
          "ok_explicito_deivison_para_buffers": True,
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
 "status_okay_sem_driver_dtbs_check", "inventar_no_camsys_isp_ccu",
 "inventar_chip_id_ou_timing", "tres_sensores_no_primeiro_ensaio",
 "energizar_sensor_agora", "energizar_wide_e_front_simultaneo",
 "inventar_num_ou_tamanho_buffer", "inventar_stride_ou_alinhamento",
 "inventar_heap_dma_buf_ou_cache_coerencia",
 "inventar_iommu_domain_ou_endereco_dma",
 "inventar_protecao_ou_pool_reservado",
 "inventar_metadados_3a_ou_timestamp_fonte",
 "inventar_fence_tipo", "assumir_zero_copy",
 "alocar_buffer_agora", "mapear_dma_agora",
 "compartilhar_dma_buf_agora",
 "assumir_buffer_igual_entre_sensores", "promover_mml_m2m_a_pipeline",
 "promover_buffer_mml_a_buffer_camera", "declarar_buffer_no_piloto"}
TOP = {"schema", "lane", "kernel_alvo", "marker", "flashable", "hw",
 "k05_pass", "camera_hardware_ready", "pipeline_ready", "authorizes",
 "authorizes_load", "authorizes_bind", "authorizes_capture",
 "authorizes_power", "authorizes_signals", "authorizes_modes",
 "authorizes_buffers", "authorizes_dma",
 "escopo", "base_fontes", "sensores_buffers", "subsistema_memoria",
 "regras_buffers", "bloqueadores", "nao_inventado", "acoes_proibidas"}

def check(d):
    e = []
    if not isinstance(d, dict):
        return ["nao_e_objeto"]
    if set(d) != TOP:
        e.append(f"chaves_top:{sorted(set(d) ^ TOP)}")
    for k, v in [("schema", "rodin-swarm-w6-73-cam6-buffers/1"),
                 ("lane", "w6-73-cam6"), ("kernel_alvo", "linux-7.3"),
                 ("marker", "NAO-FLASHABLE"), ("flashable", False),
                 ("hw", 0), ("k05_pass", False),
                 ("camera_hardware_ready", False), ("pipeline_ready", False),
                 ("authorizes", False), ("authorizes_load", False),
                 ("authorizes_bind", False), ("authorizes_capture", False),
                 ("authorizes_power", False), ("authorizes_signals", False),
                 ("authorizes_modes", False), ("authorizes_buffers", False),
                 ("authorizes_dma", False)]:
        if d.get(k) != v or (isinstance(v, bool) and d.get(k) is not v):
            e.append(f"{k}={d.get(k)!r}!={v!r}")
    if isinstance(d.get("hw"), bool):
        e.append("hw_bool")
    sens = d.get("sensores_buffers")
    if sens != SENSORES:
        e.append("sensores_buffers_divergem_do_contrato")
    if isinstance(sens, list):
        for s in sens:
            if not isinstance(s, dict):
                e.append("sensor_nao_objeto"); continue
            for campo in BUFFERS_NULL:
                if s.get(campo) is not None:
                    e.append(f"{campo}_inventado:{s.get('papel')}")
            if s.get("status_proposto") != "disabled":
                e.append(f"sensor_nao_disabled:{s.get('papel')}")
            if s.get("buffers_estado") != "nao_verificado":
                e.append(f"buffers_verificados_sem_fonte:{s.get('papel')}")
        pais = {s.get("papel"): s.get("i2c_parent") for s in sens
                if isinstance(s, dict)}
        if pais.get("wide") is not None:
            e.append("pai_wide_fixado_sem_s1_B1")
    for nome, exp in (("subsistema_memoria", MEMORIA),
                      ("regras_buffers", REGRAS)):
        if d.get(nome) != exp:
            e.append(f"{nome}_diverge:{d.get(nome)!r}")
    regras = d.get("regras_buffers") if isinstance(d.get("regras_buffers"), dict) else {}
    for k in ("alocar_buffer_autorizado_agora",
              "mapear_dma_autorizado_agora",
              "compartilhar_dma_buf_autorizado_agora", "buffer_no_piloto",
              "zero_copy_assumido"):
        if regras.get(k) is not False:
            e.append(f"buffer_autorizado_agora:{k}")
    exp_bl = [{"id": k, "status": "open", "trava": BLOCKERS[k]}
              for k in sorted(BLOCKERS)]
    if d.get("bloqueadores") != exp_bl:
        e.append("bloqueadores_B1_B6_nao_todos_abertos_ou_trava_diverge")
    if set(d.get("acoes_proibidas") or []) != PROIBIDAS:
        e.append("proibidas_divergem")
    if not isinstance(d.get("nao_inventado"), list) or len(d["nao_inventado"]) < 8:
        e.append("nao_inventado_curto")
    if not isinstance(d.get("base_fontes"), list) or len(d["base_fontes"]) < 5:
        e.append("base_fontes_curta")
    if not isinstance(d.get("escopo"), str) or "NAO-FLASHABLE" not in d["escopo"]:
        e.append("escopo_sem_marker")
    return e

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default=str(HERE / "buffers.json"))
    a = ap.parse_args(argv)
    try:
        d = json.loads(pathlib.Path(a.path).read_text())
    except Exception as ex:
        print(json.dumps({"verdict": "REJECT", "errors": [f"leitura:{ex}"]}))
        return 2
    errs = check(d)
    out = {"verdict": "REJECT" if errs
           else "BUFFERS_CONTRATO_CONSISTENTE_B1_B6_ABERTOS",
           "errors": errs, "marker": "NAO-FLASHABLE", "hw": 0,
           "authorizes": False, "authorizes_buffers": False,
           "authorizes_dma": False,
           "pipeline_ready": False, "k05_pass": False,
           "authorizes_power": False, "authorizes_load": False,
           "authorizes_bind": False, "authorizes_capture": False}
    print(json.dumps(out, ensure_ascii=False))
    return 2 if errs else 0

if __name__ == "__main__":
    sys.exit(main())
