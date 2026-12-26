#!/usr/bin/env python3
"""Regenera matriz.json + fixtures (1 pass, >=12 fail) do binder9."""
import copy, json
from pathlib import Path
HERE = Path(__file__).parent

MATRIZ = {
    "lane": "w9-73-binder9", "kernel": "7.3", "device": "rodin",
    "soc": "MT6899", "flashable": False, "hw": 0, "authorizes": False,
    "veredito": "bloqueado-sem-userspace-android-nao-flashable",
    "necessidade_real": "nenhuma-no-arch-puro",
    "contextos": [
        {"nome": "binder", "dispositivo": "/dev/binder",
         "context_manager": "servicemanager", "manager_presente": False,
         "servico_vivo": False, "medido": False,
         "lacuna": "servicemanager e framework Android ausentes no Arch; "
                   "sem ele ninguem registra nem descobre servico neste contexto"},
        {"nome": "hwbinder", "dispositivo": "/dev/hwbinder",
         "context_manager": "hwservicemanager", "manager_presente": False,
         "servico_vivo": False, "medido": False,
         "lacuna": "hwservicemanager e HALs HIDL vendor ausentes; blob vendor "
                   "nao roda no Arch mainline sem a pilha Android inteira"},
        {"nome": "vndbinder", "dispositivo": "/dev/vndbinder",
         "context_manager": "vndservicemanager", "manager_presente": False,
         "servico_vivo": False, "medido": False,
         "lacuna": "vndservicemanager e servicos vendor AIDL ausentes; "
                   "contexto sem dono nao entrega funcao nenhuma"},
    ],
    "config": [
        {"simbolo": "CONFIG_ANDROID_BINDER_IPC", "estado": "nao-medido",
         "proposto": "desligado-no-arch-puro", "medido": False},
        {"simbolo": "CONFIG_ANDROID_BINDERFS", "estado": "nao-medido",
         "proposto": "desligado-no-arch-puro", "medido": False},
        {"simbolo": "CONFIG_ANDROID_BINDER_DEVICES", "estado": "nao-medido",
         "proposto": "padrao-se-um-dia-ativado", "medido": False},
        {"simbolo": "CONFIG_ANDROID_BINDER_IPC_SELFTEST", "estado": "nao-medido",
         "proposto": "desligado", "medido": False},
    ],
    "cenarios": [
        {"id": "arch-puro",
         "precondicoes": ["systemd/dbus como IPC do sistema",
                          "nenhum daemon Android instalado"],
         "presente": False,
         "veredito_cenario": "binder desnecessario: dbus e sockets cobrem o "
                             "IPC; ligar binder so amplia superficie sem consumidor"},
        {"id": "waydroid-futuro",
         "precondicoes": ["binderfs montado em /dev/binderfs",
                          "imagem Android e servicemanager do container",
                          "ashmem ou memfd para o container"],
         "presente": False,
         "veredito_cenario": "condicional: so faria sentido com Waydroid "
                             "decidido e provado; hoje nao instalado nem medido"},
        {"id": "hal-vendor-reaproveitada",
         "precondicoes": ["HALs HIDL/AIDL vendor executaveis no Arch",
                          "hwservicemanager e selinux Android compativeis",
                          "blobs e bibliotecas vendor licenciados e presentes"],
         "presente": False,
         "veredito_cenario": "inviavel como atalho: HAL ausente nao nasce de "
                             "simbolo de kernel; subsistema se resolve no mainline"},
    ],
    "acoes_agora": [], "servicos_vivos": [], "aplicado": False, "medido": False,
}

def mut(fn):
    d = copy.deepcopy(MATRIZ); fn(d); return d

FIXTURES = {
    "pass-matriz": MATRIZ,
    "fail-authorizes-true": mut(lambda d: d.update(authorizes=True)),
    "fail-authorizes-string-false": mut(lambda d: d.update(authorizes="false")),
    "fail-authorizes-zero": mut(lambda d: d.update(authorizes=0)),
    "fail-flashable-true": mut(lambda d: d.update(flashable=True)),
    "fail-hw-um": mut(lambda d: d.update(hw=1)),
    "fail-hw-bool": mut(lambda d: d.update(hw=False)),
    "fail-servico-vivo": mut(lambda d: d["contextos"][0].update(servico_vivo=True)),
    "fail-manager-presente": mut(lambda d: d["contextos"][1].update(manager_presente=True)),
    "fail-contexto-faltando": mut(lambda d: d.update(contextos=d["contextos"][:2])),
    "fail-contexto-trocado": mut(lambda d: d["contextos"].reverse()),
    "fail-dispositivo-errado": mut(lambda d: d["contextos"][0].update(dispositivo="/dev/binderX")),
    "fail-necessidade-promovida": mut(lambda d: d.update(necessidade_real="condicional-se-waydroid")),
    "fail-necessidade-inventada": mut(lambda d: d.update(necessidade_real="essencial")),
    "fail-config-medido": mut(lambda d: d["config"][0].update(medido=True)),
    "fail-config-estado-inventado": mut(lambda d: d["config"][1].update(estado="ligado")),
    "fail-config-proposto-ligado": mut(lambda d: d["config"][0].update(proposto="ligado")),
    "fail-cenario-presente": mut(lambda d: d["cenarios"][1].update(presente=True)),
    "fail-acoes-agora": mut(lambda d: d.update(acoes_agora=["montar binderfs"])),
    "fail-servicos-vivos": mut(lambda d: d.update(servicos_vivos=["servicemanager"])),
    "fail-veredito-promovido": mut(lambda d: d.update(veredito="binder-pronto")),
    "fail-campo-extra": mut(lambda d: d.update(extra=1)),
    "fail-contrabando-acentuado": mut(lambda d: d["contextos"][0].update(lacuna="serviço vivo confirmado")),
    "fail-kernel-66": mut(lambda d: d.update(kernel="6.6")),
    "fail-lane-errada": mut(lambda d: d.update(lane="w9-73-binder8")),
    "fail-aplicado-true": mut(lambda d: d.update(aplicado=True)),
    "fail-lacuna-vazia": mut(lambda d: d["contextos"][2].update(lacuna="")),
}

def main():
    (HERE / "matriz.json").write_text(
        json.dumps(MATRIZ, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    fx = HERE / "fixtures"; fx.mkdir(exist_ok=True)
    for nome, d in FIXTURES.items():
        (fx / f"{nome}.json").write_text(
            json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"matriz + {len(FIXTURES)} fixtures")

if __name__ == "__main__":
    main()
