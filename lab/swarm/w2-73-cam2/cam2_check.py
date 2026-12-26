#!/usr/bin/env python3
"""w2-73-cam2: gates de bring-up da camera 7.3, em etapas sem atalho.

NAO-FLASHABLE, HW=0, offline, fail-closed. Complementa w1-73-cam
(grafo pipeline sensor->CSI->seninf/camsys/CCU, B1-B6 abertos),
w4-73-cam (sensores disabled) e w5-73-cam2 (matriz H1xH2 + ponte
S1) sem refaze-las: aqui o entregavel e a ORDEM gated de um ensaio
futuro hipotetico. Nenhuma etapa de HW esta pronta, nenhuma pode
ser pulada, o sensor piloto nao esta selecionado e fechar um
bloqueador nao libera as etapas travadas pelos demais.
rc0 = gates consistentes (B1-B6 abertos); rc2 = REJECT.
Nunca autoriza carga/bind/captura/flash/reboot/UFS/I2C; K05 nao provado.
"""
import argparse, json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent

# (id, ordem, estado, requer, bloqueadores_que_travam, evidencia, aborto)
STAGES = [
 ("E0_contrato_offline", 0, "permitido_offline", [], [],
  "checker w1 rc0 + checker w2 rc0 sobre os contratos versionados",
  "divergencia de contrato: parar e corrigir offline, sem aparelho"),
 ("E1_recibo_pareado_s1", 1, "bloqueada", ["E0_contrato_offline"], ["B1", "B2"],
  "recibo S1 pareado ao boot atual resolvendo H1 i2c@11cb1000 x H2 i2c@11f00000, com revisao humana",
  "sem pareamento ou pai ambiguo: B1 segue aberto, nao fixar pai do wide"),
 ("E2_identidade_eletrica", 2, "bloqueada", ["E1_recibo_pareado_s1"], ["B5", "B6"],
  "fonte de chip-ID/timings por sensor e regra do WL2866D compartilhado wide/front, sem valor inventado",
  "chip-ID/timing sem fonte ou energizacao simultanea: abortar antes de qualquer bind"),
 ("E3_binding_sensor_unico", 3, "bloqueada", ["E2_identidade_eletrica"], ["B2", "B5"],
  "driver+DT do unico sensor piloto com dtbs_check e status revisado; tres sensores nao entram juntos",
  "probe/bind sem OK explicito ou mais de um sensor: abortar, voltar a disabled"),
 ("E4_grafo_media_seninf_camsys", 4, "bloqueada", ["E3_binding_sensor_unico"], ["B4"],
  "seninf/camsys mt6899 upstream reais (compatible/reg/clocks fontados) e grafo media/subdev observado",
  "no inventado ou mml_m2m promovido a pipeline: abortar, binding nao da pipeline"),
 ("E5_ccu_ccd_pipeline", 5, "bloqueada", ["E4_grafo_media_seninf_camsys"], ["B3", "B4"],
  "CCD/CCU mt6899 fontados e arestas do grafo verificadas em HW, uma a uma",
  "aresta nao verificada ou CCU ausente: pipeline segue nao pronto"),
 ("E6_captura_e_k05", 6, "bloqueada", ["E5_ccu_ccd_pipeline"],
  ["B1", "B2", "B3", "B4", "B5", "B6"],
  "captura/frame reproduzivel com B1-B6 fechados em lanes proprias e criterio K05 pre-registrado",
  "qualquer bloqueador aberto ou frame ausente: K05 nao provado, sem captura de atalho"),
]
BLOCKERS = {
 "B1": "pai I2C do wide; fragmento wide sem pai fixado",
 "B2": "kit pareado/CRC; carga",
 "B3": "CCD/CCU; pipeline completo",
 "B4": "sem seninf/camsys/CCU upstream mt6899 ISP8; binding de sensor nao da pipeline",
 "B5": "chip-ID/timings sem fonte; identidade eletrica",
 "B6": "WL2866D compartilhado wide/front; energizar simultaneo",
}
PILOTO = {"sensor_selecionado": None, "max_sensores_simultaneos": 1,
          "tres_sensores_no_primeiro_ensaio": False, "flash_no_piloto": False,
          "af_vcm_no_piloto": False, "status_antes_do_gate": "disabled"}
TRANSICAO = {"revisao_humana_obrigatoria": True,
             "ok_explicito_deivison_para_hw": True,
             "evidencia_pareada_obrigatoria": True,
             "pular_etapa": False, "fechar_bloqueador_nesta_lane": False}
PROIBIDAS = {"flash", "reboot", "troca_de_slot", "escrita_ufs", "escrita_gpt",
 "playback_dl0", "i2cdetect", "i2c_raw", "ler_eeprom_calibracao", "abrir_mtk_ccd",
 "carga_sem_ok_explicito", "bind_probe_sensor", "captura_stream",
 "fixar_pai_wide_sem_s1", "fechar_b1_nesta_lane", "pular_etapa_de_gate",
 "selecionar_sensor_piloto_agora", "tres_sensores_no_primeiro_ensaio",
 "ativar_flash_no_piloto", "mover_af_no_piloto", "promover_mml_a_pipeline",
 "inventar_no_seninf_camsys_ccu", "inventar_chip_id_ou_timing",
 "status_okay_sem_driver_dtbs_check"}
TOP = {"schema", "lane", "kernel_alvo", "marker", "flashable", "hw", "k05_pass",
 "camera_hardware_ready", "pipeline_ready", "authorizes_load", "authorizes_bind",
 "authorizes_capture", "escopo", "base_fontes", "etapas", "bloqueadores",
 "piloto", "transicao_entre_etapas", "nao_inventado", "acoes_proibidas"}

def expected_stages():
    return [{"id": i, "ordem": o, "estado": e, "requer": list(r),
             "bloqueadores_que_travam": list(b), "autoriza_hw": False,
             "evidencia_exigida": ev, "criterio_aborto": ab}
            for i, o, e, r, b, ev, ab in STAGES]

def check(d):
    e = []
    if not isinstance(d, dict):
        return ["nao_e_objeto"]
    if set(d) != TOP:
        e.append(f"chaves_top:{sorted(set(d) ^ TOP)}")
    for k, v in [("schema", "rodin-swarm-w2-73-cam2-gates/1"),
                 ("lane", "w2-73-cam2"), ("kernel_alvo", "linux-7.3"),
                 ("marker", "NAO-FLASHABLE"), ("flashable", False), ("hw", 0),
                 ("k05_pass", False), ("camera_hardware_ready", False),
                 ("pipeline_ready", False), ("authorizes_load", False),
                 ("authorizes_bind", False), ("authorizes_capture", False)]:
        if d.get(k) != v or (isinstance(v, bool) and d.get(k) is not v):
            e.append(f"{k}={d.get(k)!r}!={v!r}")
    # Etapas: igualdade exata + semantica anti-atalho explicita.
    etapas = d.get("etapas")
    if etapas != expected_stages():
        e.append("etapas_divergem_do_contrato")
    if isinstance(etapas, list):
        ids = [s.get("id") for s in etapas if isinstance(s, dict)]
        if len(ids) != len(set(ids)):
            e.append("etapa_duplicada")
        for idx, s in enumerate(etapas):
            if not isinstance(s, dict):
                e.append("etapa_nao_objeto"); continue
            if s.get("ordem") != idx:
                e.append(f"ordem_quebrada:{s.get('id')}")
            # Sem pulo: cada etapa (exceto E0) requer exatamente a anterior.
            want = [] if idx == 0 else [etapas[idx - 1].get("id")]
            if s.get("requer") != want:
                e.append(f"atalho_ou_requer_errado:{s.get('id')}")
            if s.get("autoriza_hw") is not False:
                e.append(f"etapa_autoriza_hw:{s.get('id')}")
            if idx > 0 and s.get("estado") != "bloqueada":
                e.append(f"etapa_hw_nao_bloqueada:{s.get('id')}={s.get('estado')}")
            if not s.get("evidencia_exigida") or not s.get("criterio_aborto"):
                e.append(f"etapa_sem_evidencia_ou_aborto:{s.get('id')}")
    # Bloqueadores B1-B6 todos abertos, com a trava registrada.
    bl = d.get("bloqueadores")
    exp_bl = [{"id": k, "status": "open", "trava": BLOCKERS[k]}
              for k in sorted(BLOCKERS)]
    if bl != exp_bl:
        e.append("bloqueadores_B1_B6_nao_todos_abertos_ou_trava_diverge")
    # Piloto nao selecionado, um sensor, sem flash/AF.
    if d.get("piloto") != PILOTO:
        e.append(f"piloto_diverge:{d.get('piloto')!r}")
    if d.get("transicao_entre_etapas") != TRANSICAO:
        e.append(f"transicao_diverge:{d.get('transicao_entre_etapas')!r}")
    if set(d.get("acoes_proibidas") or []) != PROIBIDAS:
        e.append("proibidas_divergem")
    if not isinstance(d.get("nao_inventado"), list) or len(d["nao_inventado"]) < 5:
        e.append("nao_inventado_curto")
    if not isinstance(d.get("base_fontes"), list) or len(d["base_fontes"]) < 3:
        e.append("base_fontes_curta")
    if not isinstance(d.get("escopo"), str) or "NAO-FLASHABLE" not in d["escopo"]:
        e.append("escopo_sem_marker")
    return e

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default=str(HERE / "bringup_gates.json"))
    a = ap.parse_args(argv)
    try:
        d = json.loads(pathlib.Path(a.path).read_text())
    except Exception as ex:
        print(json.dumps({"verdict": "REJECT", "errors": [f"leitura:{ex}"]}))
        return 2
    errs = check(d)
    out = {"verdict": "REJECT" if errs else "GATES_CONSISTENTES_B1_B6_ABERTOS",
           "errors": errs, "marker": "NAO-FLASHABLE", "hw": 0,
           "etapas_hw_prontas": 0, "sensor_piloto": None,
           "pipeline_ready": False, "k05_pass": False,
           "authorizes_load": False, "authorizes_bind": False,
           "authorizes_capture": False}
    print(json.dumps(out, ensure_ascii=False))
    return 2 if errs else 0

if __name__ == "__main__":
    sys.exit(main())
