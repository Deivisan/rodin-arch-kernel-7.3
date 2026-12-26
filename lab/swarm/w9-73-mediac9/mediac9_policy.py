"""Politica mediac9: media-controller (MC API) no kernel 7.3 rodin/MT6899.

Eixo novo vs w1-73-cam (grafo pipeline esperado/B1-B6), w2 (gates),
w3 (alimentacao), w4 (MCLK/GPIO), w5 (modos CSI-2/PHY) e w6 (buffers/
DMA): aqui o objeto e a topologia que o media-controller expoe ao
userspace -- entidades, pads, links e interfaces de devnode
(MEDIA_IOC_G_TOPOLOGY / media-ctl). Sem seninf/camsys/CCU mt6899
upstream e com os tres sensores disabled, nenhuma entidade existe
para registrar, nenhum link existe para habilitar e nenhum
/dev/media* de camera existe para abrir. Pipeline nunca alegado.
NAO-FLASHABLE, HW=0, authorizes=false.
"""
LANE = "w9-73-mediac9"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "MT6899"
VEREDITO_TETO = "bloqueado-sem-media-device-nao-flashable"
# (id, tipo, sensor ou None, status) -- ancoras de w1; resto null.
ENTIDADES = (
    ("imx882-wide", "sensor", "IMX882", "disabled"),
    ("ov20b-front", "sensor", "OV20B", "disabled"),
    ("sc820cs-ultrawide", "sensor", "SC820CS", "disabled"),
    ("seninf", "receptor-csi", None, "ausente-upstream"),
    ("camsys-isp", "processador", None, "ausente-upstream"),
    ("ccu", "processador", None, "ausente-upstream"),
)
# (origem, destino) -- arestas hipoteticas do desenho, nunca habilitadas.
LINKS = (
    ("imx882-wide", "seninf"),
    ("ov20b-front", "seninf"),
    ("sc820cs-ultrawide", "seninf"),
    ("seninf", "camsys-isp"),
    ("camsys-isp", "ccu"),
)
INTERFACES = ("media", "v4l-video", "v4l-subdev")
TOP_KEYS = {
    "lane", "kernel", "device", "soc", "flashable", "hw", "authorizes",
    "veredito", "pipeline_alegado", "media_device_presente",
    "entidades", "links", "interfaces", "acoes_agora",
    "aplicado", "medido",
}
ENTIDADE_KEYS = {"id", "tipo", "sensor", "status", "entity_id",
                 "funcao_mc", "pads", "registrada", "medido", "lacuna"}
LINK_KEYS = {"origem", "destino", "source_pad", "sink_pad", "flags",
             "habilitado", "verificado", "lacuna"}
INTERFACE_KEYS = {"tipo", "presente", "devnode", "major", "minor",
                  "medido", "lacuna"}
# Campos que so um registro real preencheria: todos null, sem excecao.
ENTIDADE_NULOS = ("entity_id", "funcao_mc", "pads")
LINK_NULOS = ("source_pad", "sink_pad", "flags")
INTERFACE_NULOS = ("devnode", "major", "minor")
# Alegacoes proibidas (normalizadas NFKD, sem acento): nada aqui prova
# entidade, link, devnode ou captura; quem afirmar, reprova.
CONTRABANDO = (
    "pipeline pronto", "pipeline funcionando", "pipeline verificado",
    "media device presente", "entidade registrada", "link habilitado",
    "link ativo", "topologia medida", "grafo verificado",
    "captura funcionando", "sensor funcionando", "camera funcionando",
    "flash autorizado", "pronto para flash", "hw validado",
    "devnode presente", "media-ctl ok",
)
