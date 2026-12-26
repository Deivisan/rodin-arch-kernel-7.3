#!/usr/bin/env python3
"""w1-73-cam: contrato do grafo pipeline 7.3 (sensor->CSI->seninf/camsys/CCU).

NAO-FLASHABLE, HW=0, offline, fail-closed. Complementa w4-73-cam
(sensores/B1) e w5-73-cam2 (matriz H1xH2/ponte S1) sem refaze-las:
aqui o grafo esperado fica explicito com seninf/camsys/CCU mt6899
AUSENTES upstream (B4) -- nenhum compatible/reg/clock inventado,
nenhuma aresta verificada em HW, mml do 6.6 nao vira pipeline.
rc0 = contrato consistente (B1-B6 abertos); rc2 = REJECT.
Nunca autoriza carga/bind/captura/flash/reboot/UFS; K05 nao provado.
"""
import argparse, json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
SENSORS = {
 "wide": ("Sony IMX882","sony,imx882","0x10",2,None,["avdd1","avdd","dvdd","afvdd","dovdd"],"camera-eeprom0@51"),
 "front": ("OmniVision OV20B","ovti,ov20b","0x10",0,"/soc/i2c@11d10000/sensor1@10",["avdd1","avdd","dvdd","dovdd"],"camera-eeprom1@51"),
 "ultrawide": ("SmartSens SC820CS","smartsens,sc820cs","0x36",4,"/soc/i2c@11b70000/sensor2@36",["avdd1","avdd","dvdd","dovdd"],"camera-eeprom2@50"),
}
NODES = {
 "csi2_wide": ("csi_port",2,"esperado_nao_verificado",None,None),
 "csi0_front": ("csi_port",0,"esperado_nao_verificado",None,None),
 "csi4_ultrawide": ("csi_port",4,"esperado_nao_verificado",None,None),
 "seninf_mt6899": ("seninf",None,"ausente_upstream",None,None),
 "camsys_mt6899": ("camsys",None,"ausente_upstream",None,None),
 "ccu_mt6899": ("ccu",None,"ausente_upstream",None,None),
 "vcm_main": ("vcm",None,"no_separado_disabled","mediatek,main_vcm","0x0c"),
 "mml_m2m_66": ("mml",None,"observado_so_66_nao_e_pipeline_camera",None,None),
}
EDGES = {("wide","csi2_wide","esperada_nao_verificada"),("front","csi0_front","esperada_nao_verificada"),
 ("ultrawide","csi4_ultrawide","esperada_nao_verificada"),("csi2_wide","seninf_mt6899","bloqueada_b4"),
 ("csi0_front","seninf_mt6899","bloqueada_b4"),("csi4_ultrawide","seninf_mt6899","bloqueada_b4"),
 ("seninf_mt6899","camsys_mt6899","bloqueada_b4"),("camsys_mt6899","ccu_mt6899","bloqueada_b3_b4")}
PROIBIDAS = {"flash","reboot","troca_de_slot","escrita_ufs","escrita_gpt","playback_dl0","i2cdetect","i2c_raw",
 "ler_eeprom_calibracao","abrir_mtk_ccd","carga_sem_ok_explicito","bind_probe_sensor","captura_stream",
 "fixar_pai_wide_sem_s1","fechar_b1_nesta_lane","status_okay_sem_driver_dtbs_check",
 "inventar_no_seninf_camsys_ccu","tres_sensores_no_primeiro_ensaio","ativar_flash_no_piloto","mover_af_no_piloto"}
TOP = {"schema","lane","kernel_alvo","marker","flashable","hw","k05_pass","camera_hardware_ready",
 "pipeline_ready","authorizes_load","authorizes_bind","authorizes_capture","escopo","base_fontes",
 "sensores","b1","nos_pipeline","arestas_esperadas","bloqueadores","nao_inventado","acoes_proibidas"}

def check(d):
    e=[]
    if not isinstance(d,dict): return ["nao_e_objeto"]
    if set(d)!=TOP: e.append(f"chaves_top:{sorted(set(d)^TOP)}")
    for k,v in [("schema","rodin-swarm-w1-73-cam-pipeline/1"),("lane","w1-73-cam"),("kernel_alvo","linux-7.3"),
                ("marker","NAO-FLASHABLE"),("flashable",False),("hw",0),("k05_pass",False),
                ("camera_hardware_ready",False),("pipeline_ready",False),("authorizes_load",False),
                ("authorizes_bind",False),("authorizes_capture",False)]:
        if d.get(k) is not v and d.get(k)!=v: e.append(f"{k}={d.get(k)!r}!={v!r}")
        if isinstance(v,bool) and d.get(k) is not v: e.append(f"{k}_nao_bool_exato")
    # sensores exatos
    ss=d.get("sensores")
    if not isinstance(ss,list) or len(ss)!=3: e.append("sensores!=3"); ss=ss if isinstance(ss,list) else []
    seen=set()
    for s in ss:
        if not isinstance(s,dict): e.append("sensor_nao_objeto"); continue
        p=s.get("papel"); seen.add(p)
        if p not in SENSORS: e.append(f"papel_desconhecido:{p}"); continue
        chip,comp,addr,csi,pai,sup,eep=SENSORS[p]
        exp={"papel":p,"chip":chip,"compatible_proposto_73":comp,"addr":addr,"csi_port":csi,
             "status_proposto":"disabled","chip_id_esperado":None,"pai_i2c":pai,"supplies":sup,"eeprom":eep}
        if s!=exp: e.append(f"sensor_{p}_diverge:{sorted(k for k in set(s)|set(exp) if s.get(k)!=exp.get(k))}")
    if seen!=set(SENSORS): e.append(f"papeis:{sorted(map(str,seen))}")
    # B1 aberto, duas hipoteses fontadas
    b1=d.get("b1") or {}
    if b1.get("status")!="open" or b1.get("fechado") is not False or b1.get("selected_parent") is not None:
        e.append("b1_nao_aberto")
    hip={(h.get("id"),h.get("pai")) for h in b1.get("hipoteses",[]) if isinstance(h,dict)}
    if hip!={("H1","i2c@11cb1000"),("H2","i2c@11f00000")}: e.append(f"hipoteses:{hip}")
    if any(not h.get("fonte") for h in b1.get("hipoteses",[]) if isinstance(h,dict)): e.append("hipotese_sem_fonte")
    # nos: upstream ausente, nada inventado
    ns=d.get("nos_pipeline")
    if not isinstance(ns,list): e.append("nos_nao_lista"); ns=[]
    ids=set()
    for n in ns:
        if not isinstance(n,dict): e.append("no_nao_objeto"); continue
        i=n.get("id"); ids.add(i)
        if i not in NODES: e.append(f"no_desconhecido_inventado:{i}"); continue
        tipo,csi,estado,comp,reg=NODES[i]
        exp={"id":i,"tipo":tipo,"estado_73":estado,"compatible":comp,"reg":reg}
        if csi is not None: exp["csi_port"]=csi
        if n!=exp: e.append(f"no_{i}_diverge:{sorted(k for k in set(n)|set(exp) if n.get(k)!=exp.get(k))}")
    if ids!=set(NODES): e.append(f"nos:{sorted(map(str,ids))}")
    # arestas exatas, nenhuma verificada
    es=d.get("arestas_esperadas")
    if not isinstance(es,list): e.append("arestas_nao_lista"); es=[]
    got=set()
    for a in es:
        if not isinstance(a,dict) or set(a)!={"de","para","estado","verificada_hw"}:
            e.append(f"aresta_malformada:{a}"); continue
        got.add((a["de"],a["para"],a["estado"]))
        if a["verificada_hw"] is not False: e.append(f"aresta_verificada_hw:{a['de']}->{a['para']}")
    if got!=EDGES: e.append(f"arestas_divergem:extra={sorted(got-EDGES)} falta={sorted(EDGES-got)}")
    # bloqueadores B1-B6 abertos
    bl=d.get("bloqueadores")
    if not isinstance(bl,list) or [(b.get("id"),b.get("status")) for b in bl if isinstance(b,dict)]!=[(f"B{i}","open") for i in range(1,7)]:
        e.append("bloqueadores_B1_B6_nao_todos_abertos")
    if any(not b.get("trava") for b in bl if isinstance(b,dict)) if isinstance(bl,list) else True:
        e.append("bloqueador_sem_trava")
    if set(d.get("acoes_proibidas") or [])!=PROIBIDAS: e.append("proibidas_divergem")
    if not d.get("nao_inventado") or len(d["nao_inventado"])<5: e.append("nao_inventado_curto")
    if not d.get("base_fontes") or len(d["base_fontes"])<3: e.append("base_fontes_curta")
    return e

def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument("path",nargs="?",default=str(HERE/"pipeline.json")); a=ap.parse_args(argv)
    try: d=json.loads(pathlib.Path(a.path).read_text())
    except Exception as ex: print(json.dumps({"verdict":"REJECT","errors":[f"leitura:{ex}"]})); return 2
    errs=check(d)
    out={"verdict":"REJECT" if errs else "PIPELINE_CONTRATO_CONSISTENTE_B1_B6_ABERTOS","errors":errs,
         "marker":"NAO-FLASHABLE","hw":0,"b1_closed":False,"selected_parent":None,"pipeline_ready":False,
         "k05_pass":False,"authorizes_load":False,"authorizes_bind":False,"authorizes_capture":False}
    print(json.dumps(out,ensure_ascii=False)); return 2 if errs else 0
if __name__=="__main__": sys.exit(main())
