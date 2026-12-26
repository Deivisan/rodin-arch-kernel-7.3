#!/usr/bin/env python3
"""w4-73-cam4: contrato de sinais de controle da camera 7.3.

NAO-FLASHABLE, HW=0, offline, fail-closed. Complementa w1-73-cam
(grafo pipeline), w2-73-cam2 (gates E0-E6) e w3-73-cam3
(alimentacao/B6) sem refaze-las: aqui o entregavel e o que se sabe
e o que NAO se sabe dos sinais de controle -- MCLK, reset, powerdown,
GPIO/pinctrl, clocks, interrupcao, EEPROM de calibracao e flash LED
sao explicitamente null/nao_verificado por sensor, nunca inventados
(pino, polaridade, frequencia, delay). Ancoras conhecidas vem de w1:
enderecos, portas CSI, pais I2C (wide null por B1) e VCM @0x0c.
rc0 = contrato consistente (B1-B6 abertos); rc2 = REJECT. Nunca
autoriza alternar GPIO, ligar MCLK, energizar, carga, bind, captura,
flash, reboot, UFS ou I2C; K05 nao provado.
"""
import argparse, json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent

SINAIS_NULL = ["mclk_fonte", "mclk_frequencia_hz", "reset_gpio",
               "reset_polaridade", "reset_delay_us", "pwdn_gpio",
               "pwdn_polaridade", "pwdn_delay_us", "pinctrl_estado",
               "clocks", "interrupcao", "eeprom_calibracao",
               "flash_led_relacao", "chip_id"]
def _sensor(papel, chip, reg, csi, pai):
    d = {"papel": papel, "chip": chip, "reg": reg, "csi": csi,
         "i2c_parent": pai, "status_proposto": "disabled",
         "sinais_estado": "nao_verificado"}
    d.update({k: None for k in SINAIS_NULL})
    return d
# Ancoras exatamente como registradas em w1-73-cam (pipeline.json).
SENSORES = [
 _sensor("wide", "Sony IMX882", "0x10", "CSI2", None),
 _sensor("front", "OmniVision OV20B", "0x10", "CSI0", "i2c@11d10000"),
 _sensor("ultrawide", "SmartSens SC820CS", "0x36", "CSI4", "i2c@11b70000"),
]
VCM = {"compatible": "mediatek,main_vcm", "reg": "0x0c",
       "estado": "no_separado_disabled", "gpio": None,
       "mover_no_piloto": False, "relacao_com_afvdd": None}
FLASH = {"estado": "nao_verificado", "gpio": None, "alimentacao": None,
         "relacao_sensor": None, "usar_no_piloto": False}
EEPROM = {"estado": "nao_verificado", "endereco": None,
          "relacao_sensor": None, "ler_agora": False}
REGRAS = {"alternar_gpio_autorizado_agora": False,
          "ligar_mclk_autorizado_agora": False,
          "toggle_reset_pwdn_autorizado_agora": False,
          "ler_eeprom_autorizado_agora": False,
          "flash_no_piloto": False, "af_vcm_no_piloto": False,
          "status_antes_do_gate": "disabled",
          "fechar_b1_nesta_lane": False,
          "ok_explicito_deivison_para_sinais": True,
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
 "inventar_gpio_reset_ou_pwdn", "inventar_mclk_fonte_ou_frequencia",
 "inventar_polaridade_ou_delay_de_sinal", "inventar_pinctrl_de_sensor",
 "inventar_clock_ou_interrupcao_de_sensor",
 "inventar_eeprom_ou_flash_led", "alternar_gpio_agora",
 "ligar_mclk_agora", "toggle_reset_pwdn_agora",
 "assumir_sinal_igual_entre_sensores"}
TOP = {"schema", "lane", "kernel_alvo", "marker", "flashable", "hw",
 "k05_pass", "camera_hardware_ready", "pipeline_ready", "authorizes_load",
 "authorizes_bind", "authorizes_capture", "authorizes_power",
 "authorizes_signals", "escopo", "base_fontes", "sensores_sinais",
 "vcm", "flash_led", "eeprom", "regras_sinais", "bloqueadores",
 "nao_inventado", "acoes_proibidas"}

def check(d):
    e = []
    if not isinstance(d, dict):
        return ["nao_e_objeto"]
    if set(d) != TOP:
        e.append(f"chaves_top:{sorted(set(d) ^ TOP)}")
    for k, v in [("schema", "rodin-swarm-w4-73-cam4-signals/1"),
                 ("lane", "w4-73-cam4"), ("kernel_alvo", "linux-7.3"),
                 ("marker", "NAO-FLASHABLE"), ("flashable", False),
                 ("hw", 0), ("k05_pass", False),
                 ("camera_hardware_ready", False), ("pipeline_ready", False),
                 ("authorizes_load", False), ("authorizes_bind", False),
                 ("authorizes_capture", False), ("authorizes_power", False),
                 ("authorizes_signals", False)]:
        if d.get(k) != v or (isinstance(v, bool) and d.get(k) is not v):
            e.append(f"{k}={d.get(k)!r}!={v!r}")
    if isinstance(d.get("hw"), bool):
        e.append("hw_bool")
    sens = d.get("sensores_sinais")
    if sens != SENSORES:
        e.append("sensores_sinais_divergem_do_contrato")
    if isinstance(sens, list):
        for s in sens:
            if not isinstance(s, dict):
                e.append("sensor_nao_objeto"); continue
            for campo in SINAIS_NULL:
                if s.get(campo) is not None:
                    e.append(f"{campo}_inventado:{s.get('papel')}")
            if s.get("status_proposto") != "disabled":
                e.append(f"sensor_nao_disabled:{s.get('papel')}")
            if s.get("sinais_estado") != "nao_verificado":
                e.append(f"sinais_verificados_sem_fonte:{s.get('papel')}")
        # B1: pai do wide continua null; front/ultrawide nao mudam.
        pais = {s.get("papel"): s.get("i2c_parent") for s in sens
                if isinstance(s, dict)}
        if pais.get("wide") is not None:
            e.append("pai_wide_fixado_sem_s1_B1")
    for nome, exp in (("vcm", VCM), ("flash_led", FLASH),
                      ("eeprom", EEPROM), ("regras_sinais", REGRAS)):
        if d.get(nome) != exp:
            e.append(f"{nome}_diverge:{d.get(nome)!r}")
    regras = d.get("regras_sinais") if isinstance(d.get("regras_sinais"), dict) else {}
    for k in ("alternar_gpio_autorizado_agora", "ligar_mclk_autorizado_agora",
              "toggle_reset_pwdn_autorizado_agora",
              "ler_eeprom_autorizado_agora"):
        if regras.get(k) is not False:
            e.append(f"sinal_autorizado_agora:{k}")
    exp_bl = [{"id": k, "status": "open", "trava": BLOCKERS[k]}
              for k in sorted(BLOCKERS)]
    if d.get("bloqueadores") != exp_bl:
        e.append("bloqueadores_B1_B6_nao_todos_abertos_ou_trava_diverge")
    if set(d.get("acoes_proibidas") or []) != PROIBIDAS:
        e.append("proibidas_divergem")
    if not isinstance(d.get("nao_inventado"), list) or len(d["nao_inventado"]) < 8:
        e.append("nao_inventado_curto")
    if not isinstance(d.get("base_fontes"), list) or len(d["base_fontes"]) < 3:
        e.append("base_fontes_curta")
    if not isinstance(d.get("escopo"), str) or "NAO-FLASHABLE" not in d["escopo"]:
        e.append("escopo_sem_marker")
    return e

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default=str(HERE / "signals.json"))
    a = ap.parse_args(argv)
    try:
        d = json.loads(pathlib.Path(a.path).read_text())
    except Exception as ex:
        print(json.dumps({"verdict": "REJECT", "errors": [f"leitura:{ex}"]}))
        return 2
    errs = check(d)
    out = {"verdict": "REJECT" if errs
           else "SINAIS_CONTRATO_CONSISTENTE_B1_B6_ABERTOS",
           "errors": errs, "marker": "NAO-FLASHABLE", "hw": 0,
           "authorizes_signals": False, "pipeline_ready": False,
           "k05_pass": False, "authorizes_power": False,
           "authorizes_load": False, "authorizes_bind": False,
           "authorizes_capture": False}
    print(json.dumps(out, ensure_ascii=False))
    return 2 if errs else 0

if __name__ == "__main__":
    sys.exit(main())
