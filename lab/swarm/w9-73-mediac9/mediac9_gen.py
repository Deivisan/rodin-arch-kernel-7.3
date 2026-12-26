#!/usr/bin/env python3
"""Regenera grafo.json + fixtures (1 pass, >=12 fail) do mediac9."""
import copy, json
from pathlib import Path
HERE = Path(__file__).parent

def ent(eid, tipo, sensor, status, lacuna):
    return {"id": eid, "tipo": tipo, "sensor": sensor, "status": status,
            "entity_id": None, "funcao_mc": None, "pads": None,
            "registrada": False, "medido": False, "lacuna": lacuna}

def lnk(orig, dest, lacuna):
    return {"origem": orig, "destino": dest, "source_pad": None,
            "sink_pad": None, "flags": None, "habilitado": False,
            "verificado": False, "lacuna": lacuna}

def itf(tipo, lacuna):
    return {"tipo": tipo, "presente": False, "devnode": None,
            "major": None, "minor": None, "medido": False, "lacuna": lacuna}

GRAFO = {
    "lane": "w9-73-mediac9", "kernel": "7.3", "device": "rodin",
    "soc": "MT6899", "flashable": False, "hw": 0, "authorizes": False,
    "veredito": "bloqueado-sem-media-device-nao-flashable",
    "pipeline_alegado": False, "media_device_presente": False,
    "entidades": [
        ent("imx882-wide", "sensor", "IMX882", "disabled",
            "sensor wide disabled e pai I2C nao fixado (B1 de w1); sem "
            "bind nao ha subdev nem entidade MC para registrar"),
        ent("ov20b-front", "sensor", "OV20B", "disabled",
            "sensor frontal disabled; entidade, funcao MC e pads so "
            "existiriam apos driver e bind, nenhum dos dois provados"),
        ent("sc820cs-ultrawide", "sensor", "SC820CS", "disabled",
            "sensor ultrawide disabled; idem frontal, nada registrado "
            "no grafo do media-controller"),
        ent("seninf", "receptor-csi", None, "ausente-upstream",
            "receptor CSI mt6899 ausente upstream (B4 de w1); sem ele "
            "nao ha entidade central nem media device de camera"),
        ent("camsys-isp", "processador", None, "ausente-upstream",
            "camsys/ISP mt6899 ausente upstream; sem compatible nem "
            "driver, nenhuma entidade de processamento existe"),
        ent("ccu", "processador", None, "ausente-upstream",
            "CCU mt6899 ausente upstream (B3 de w1); entidade de "
            "controle/3A nao existe para compor o grafo"),
    ],
    "links": [
        lnk("imx882-wide", "seninf",
            "extremos nao registrados; pads e flags de link nao tem "
            "de onde sair sem as duas entidades"),
        lnk("ov20b-front", "seninf",
            "idem: desenho de aresta, nao link do kernel; habilitar "
            "exigiria MEDIA_LNK_FL_ENABLED sobre entidades reais"),
        lnk("sc820cs-ultrawide", "seninf",
            "idem: nenhuma flag immutable/enabled pode ser alegada "
            "sem topologia lida de um media device real"),
        lnk("seninf", "camsys-isp",
            "ambos ausentes upstream; aresta interna do desenho, "
            "nunca enumerada por MEDIA_IOC_G_TOPOLOGY"),
        lnk("camsys-isp", "ccu",
            "ambos ausentes upstream; sem entidades nao ha link, "
            "e sem link nao ha caminho de captura a alegar"),
    ],
    "interfaces": [
        itf("media",
            "nenhum devnode de media-controller de camera provado; "
            "o mtk-mml-m2m medido no 6.6 nao e media device de camera"),
        itf("v4l-video",
            "nenhum no de video de captura de camera provado; video "
            "de mml nao ganha interface neste grafo"),
        itf("v4l-subdev",
            "nenhum subdev de sensor registrado; sensores disabled "
            "nao expoem devnode de subdispositivo"),
    ],
    "acoes_agora": [], "aplicado": False, "medido": False,
}

def mut(fn):
    d = copy.deepcopy(GRAFO); fn(d); return d

FIXTURES = {
    "pass-grafo": GRAFO,
    "fail-authorizes-true": mut(lambda d: d.update(authorizes=True)),
    "fail-authorizes-string-false": mut(lambda d: d.update(authorizes="false")),
    "fail-authorizes-zero": mut(lambda d: d.update(authorizes=0)),
    "fail-flashable-true": mut(lambda d: d.update(flashable=True)),
    "fail-hw-um": mut(lambda d: d.update(hw=1)),
    "fail-hw-bool": mut(lambda d: d.update(hw=False)),
    "fail-pipeline-alegado": mut(lambda d: d.update(pipeline_alegado=True)),
    "fail-media-device-presente": mut(lambda d: d.update(media_device_presente=True)),
    "fail-sensor-okay": mut(lambda d: d["entidades"][0].update(status="okay")),
    "fail-sensor-trocado": mut(lambda d: d["entidades"][0].update(sensor="OV20B")),
    "fail-entity-id-inventado": mut(lambda d: d["entidades"][0].update(entity_id=1)),
    "fail-funcao-mc-inventada": mut(lambda d: d["entidades"][1].update(funcao_mc="MEDIA_ENT_F_CAM_SENSOR")),
    "fail-pads-inventados": mut(lambda d: d["entidades"][2].update(pads=1)),
    "fail-entidade-registrada": mut(lambda d: d["entidades"][3].update(registrada=True)),
    "fail-seninf-presente": mut(lambda d: d["entidades"][3].update(status="okay")),
    "fail-entidade-faltando": mut(lambda d: d.update(entidades=d["entidades"][:5])),
    "fail-link-habilitado": mut(lambda d: d["links"][0].update(habilitado=True)),
    "fail-link-flags-inventadas": mut(lambda d: d["links"][1].update(flags=3)),
    "fail-link-pad-inventado": mut(lambda d: d["links"][2].update(source_pad=0)),
    "fail-link-verificado": mut(lambda d: d["links"][3].update(verificado=True)),
    "fail-link-extremo-trocado": mut(lambda d: d["links"][4].update(destino="seninf")),
    "fail-interface-presente": mut(lambda d: d["interfaces"][0].update(presente=True)),
    "fail-devnode-inventado": mut(lambda d: d["interfaces"][0].update(devnode="/dev/media0")),
    "fail-major-inventado": mut(lambda d: d["interfaces"][1].update(major=81)),
    "fail-acoes-agora": mut(lambda d: d.update(acoes_agora=["habilitar link"])),
    "fail-veredito-promovido": mut(lambda d: d.update(veredito="media-pronto")),
    "fail-campo-extra": mut(lambda d: d.update(extra=1)),
    "fail-contrabando-acentuado": mut(lambda d: d["entidades"][0].update(lacuna="câmera funcionando no grafo")),
    "fail-kernel-66": mut(lambda d: d.update(kernel="6.6")),
    "fail-lane-errada": mut(lambda d: d.update(lane="w9-73-mediac8")),
    "fail-aplicado-true": mut(lambda d: d.update(aplicado=True)),
    "fail-lacuna-vazia": mut(lambda d: d["links"][0].update(lacuna="")),
}

def main():
    (HERE / "grafo.json").write_text(
        json.dumps(GRAFO, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    fx = HERE / "fixtures"; fx.mkdir(exist_ok=True)
    for nome, d in FIXTURES.items():
        (fx / f"{nome}.json").write_text(
            json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"grafo + {len(FIXTURES)} fixtures")

if __name__ == "__main__":
    main()
