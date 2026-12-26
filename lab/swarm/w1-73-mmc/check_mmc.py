#!/usr/bin/env python3
"""Checker fail-closed w1-73-mmc (offline, stdlib, multi-doc).

Fundacao MMC/SD Linux 7.3/rodin: identidade do host MSDC, existencia de
slot SD/eMMC/SDIO, reguladores, clock, bus-width/UHS, pinctrl, CD/WP,
DMA/IRQ, tuning e alias/boot sao TODOS desconhecidos nesta lane.
Nenhum endereco/IRQ/clock/compatible e afirmado sem fonte+DT+log.
PASS = docs coerentes e ainda NO_GO_MMC/NAO-FLASHABLE; prova_hw=0;
authorizes_flash/probe/write=false sempre. UFS/GPT/DL0 intocados:
armazenamento interno nao e escopo MMC e nunca vira alvo aqui.
Uso: check_mmc.py [--fixture fixtures/x.json] (rc 0 PASS, 1 FAIL, 2 erro)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
FILES = {"matriz": "matriz-gate-evidencia.json",
         "inventario": "inventario-hosts.json",
         "parametros": "parametros-desconhecidos.json"}
GATES = ["HOST_MSDC_IDENTIDADE_DESCONHECIDA_73","SLOT_SD_EXISTENCIA_NAO_PROVADA",
 "EMMC_SDIO_PRESENCA_DESCONHECIDA","VMMC_VQMMC_SEM_FONTE",
 "CLOCK_FONTE_TETO_DESCONHECIDOS","BUS_WIDTH_UHS_SEM_PROVA",
 "PINCTRL_CMD_DAT_CLK_SEM_DT","CD_WP_GPIO_IRQ_DESCONHECIDOS",
 "DMA_IRQ_WAKEUP_SEM_PROVA","TUNING_SDR104_HS_SEM_LOG",
 "ALIAS_BOOT_ROOTFS_RISCO_MMCBLK","ISOLAMENTO_UFS_GPT_DL0_SEM_REVISAO"]
EVIDENCIAS = ["fonte","dt","log_probe","medicao_hw","revisao_independente"]
HOSTS = {"msdc_sd","msdc_emmc","msdc_sdio","ufs_fora_de_escopo"}
PARAMS = {"compatible","reg_base","irq","clock_fonte","clock_teto_hz",
 "bus_width","modos_uhs","vmmc_uv","vqmmc_uv","cd_gpio","wp_gpio",
 "pinctrl_estados","dma_canal","tuning"}
BASE_KEYS = {"lane","kernel","rotulo","veredito","prova_hw","flashable",
 "authorizes_flash","authorizes_probe","authorizes_write","notas"}
EXTRA_KEYS = {"matriz": {"gates","evidencias","celulas"},
              "inventario": {"estado_atual","hosts"},
              "parametros": {"parametros"}}
PROIBIDO_NOTAS = ("dd if=","mkfs","fastboot","/dev/mmcblk","root=/dev/mmc",
                  "flash boot","of=/dev/")
def load_bundle():
    return {k: json.loads((HERE/v).read_text()) for k, v in FILES.items()}
def _get(o, parts):
    for p in parts: o = o[int(p)] if isinstance(o, list) else o[p]
    return o
def apply_mutation(bundle, mut):
    b = copy.deepcopy(bundle); parts = mut["caminho"].split(".")
    parent, last = _get(b, parts[:-1]), parts[-1]
    if mut["op"] == "set":
        if isinstance(parent, list): parent[int(last)] = mut["valor"]
        else: parent[last] = mut["valor"]
    elif mut["op"] == "append": _get(b, parts).append(mut["valor"])
    elif mut["op"] == "remove_where":
        lst = _get(b, parts)
        lst.remove(next(x for x in lst if x.get(mut["campo"]) == mut["valor"]))
    elif mut["op"] == "remove_valor": _get(b, parts).remove(mut["valor"])
    else: raise ValueError(f"op desconhecida: {mut['op']}")
    return b
def check(bundle):
    e = []
    if set(bundle) != set(FILES): e.append("BUNDLE_INCOMPLETO")
    for nome, doc in bundle.items():
        if not isinstance(doc, dict): e.append("DOC_INVALIDO"); continue
        if set(doc) != BASE_KEYS | EXTRA_KEYS.get(nome, set()):
            e.append("CAMPO_DESCONHECIDO")
        if doc.get("authorizes_flash") is not False or doc.get("flashable") is not False:
            e.append("AUTORIZA_FLASH")
        if doc.get("authorizes_probe") is not False: e.append("AUTORIZA_PROBE")
        if doc.get("authorizes_write") is not False: e.append("AUTORIZA_WRITE")
        if doc.get("rotulo") != "NAO-FLASHABLE": e.append("SEM_ROTULO_NAO_FLASHABLE")
        if doc.get("veredito") != "NO_GO_MMC": e.append("VEREDITO_GO")
        # bool e subclasse de int: False nao e prova_hw=0 legitimo
        if type(doc.get("prova_hw")) is not int or doc.get("prova_hw") != 0:
            e.append("PROVA_HW_INVENTADA")
        if doc.get("lane") != "w1-73-mmc" or doc.get("kernel") != "7.3":
            e.append("LANE_DIVERGENTE")
        notas = doc.get("notas")
        if not isinstance(notas, str) or any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")
    mz, inv, par = bundle["matriz"], bundle["inventario"], bundle["parametros"]
    if mz.get("gates") != GATES or mz.get("evidencias") != EVIDENCIAS:
        e.append("MATRIZ_GATE_AUSENTE")
    pares = [(c.get("gate"), c.get("evidencia")) for c in mz.get("celulas", [])]
    if set(pares) != {(g, ev) for g in GATES for ev in EVIDENCIAS} or len(pares) != 60:
        e.append("MATRIZ_INCOMPLETA")
    if any(c.get("fecha_gate") is not False or c.get("status") != "ausente"
           or c.get("necessaria") is not True for c in mz.get("celulas", [])):
        e.append("MATRIZ_FECHA_SEM_EVIDENCIA")
    cod = [h.get("codigo") for h in inv.get("hosts", [])]
    if set(cod) != HOSTS or len(cod) != len(HOSTS): e.append("HOSTS_INCOMPLETOS")
    for h in inv.get("hosts", []):
        # existe=null: nem afirmar slot, nem afirmar ausencia sem fonte
        if h.get("existe") is not None or h.get("status") != "desconhecido" \
           or h.get("probe_provado") is not False \
           or h.get("enumeracao_provada") is not False:
            e.append("HOST_INVENTADO")
        if h.get("permite_uso") is not False: e.append("HOST_PERMITE_USO")
    if inv.get("estado_atual") != "desconhecido":
        e.append("ESTADO_ATUAL_PROVADO_SEM_LOG")
    pcod = [x.get("codigo") for x in par.get("parametros", [])]
    if set(pcod) != PARAMS or len(pcod) != len(PARAMS):
        e.append("PARAMETROS_INCOMPLETOS")
    for x in par.get("parametros", []):
        if x.get("valor") is not None or x.get("provado") is not False:
            e.append("PARAMETRO_INVENTADO")
        if x.get("default_seguro_provado") is not False:
            e.append("DEFAULT_SEGURO_SEM_PROVA")
    # cross: desconhecido nao compensa gate; gate some => cross falha tambem
    if any(x.get("valor") is None for x in par.get("parametros", [])) \
       and "HOST_MSDC_IDENTIDADE_DESCONHECIDA_73" not in mz.get("gates", []):
        e.append("CROSS_PARAMETRO_SEM_GATE")
    if inv.get("estado_atual") == "desconhecido" \
       and "SLOT_SD_EXISTENCIA_NAO_PROVADA" not in mz.get("gates", []):
        e.append("CROSS_SLOT_SEM_GATE")
    if any(h.get("existe") is None for h in inv.get("hosts", [])) \
       and "ISOLAMENTO_UFS_GPT_DL0_SEM_REVISAO" not in mz.get("gates", []):
        e.append("CROSS_ISOLAMENTO_SEM_GATE")
    return sorted(set(e))
def main(argv):
    try:
        bundle = load_bundle()
        if "--fixture" in argv:
            fx = json.loads(Path(argv[argv.index("--fixture")+1]).read_text())
            if fx.get("authorizes_flash") is not False \
               or fx.get("authorizes_probe") is not False \
               or fx.get("authorizes_write") is not False:
                raise ValueError("fixture autoriza flash/probe/write")
            bundle = apply_mutation(bundle, fx["mutacao"])
    except Exception as exc:
        print(json.dumps({"resultado": "ERRO", "authorizes_flash": False,
              "authorizes_probe": False, "authorizes_write": False,
              "detalhe": str(exc)})); return 2
    erros = check(bundle)
    print(json.dumps({"resultado": "PASS_NO_GO" if not erros else "FAIL",
          "veredito": "NO_GO_MMC", "rotulo": "NAO-FLASHABLE",
          "authorizes_flash": False, "authorizes_probe": False,
          "authorizes_write": False, "probe_mmc_proven": False,
          "erros": erros}, ensure_ascii=False))
    return 0 if not erros else 1
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
