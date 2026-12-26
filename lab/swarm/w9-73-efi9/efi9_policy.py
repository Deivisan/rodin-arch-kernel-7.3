"""Politica offline EFI stub/vars (w9-73-efi9, kernel 7.3 rodin).

Desenho apenas: nada aqui afirma presenca de firmware UEFI no rodin,
monta efivars, le variavel real ou -- em nenhuma hipotese -- escreve
variavel EFI. Sem fonte primaria conferida, presenca e CONFIG sao
null honesto; nunca inventar firmware, Secure Boot ou stub aceito.
"""
import copy
import hashlib
import json

LANE = "w9-73-efi9"
KERNEL = "7.3"
DISPOSITIVO = "rodin"
SOC = "MT6899"
VEREDITO_TETO = "bloqueado-nenhum-gate-cumprido-nao-flashable"
GATES = ["G0", "G1", "G2", "G3", "G4", "G5"]

# GUIDs sao constantes publicas da especificacao UEFI (classes global e
# security database), nao afirmacao sobre o aparelho. GUID vendor do
# rodin e desconhecido e nao entra no catalogo: inventa-lo reprova.
GUID_GLOBAL = "8be4df61-93ca-11d2-aa0d-00e098032b8c"
GUID_SECURITY_DB = "d719b2cb-3d3a-4596-a3bc-dad00e67656f"

# Bits de atributo EFI_VARIABLE_* (desenho): NV=0x1, BS=0x2, RT=0x4.
ATRIBUTO_BITS = {"NV": 1, "BS": 2, "RT": 4}

# Catalogo desenho de leitura futura (allowlist). escrita_permitida e
# False em todas, sem excecao: BootNext/BootOrder mudam o boot,
# PK/KEK/db/dbx mudam a confianca; nenhuma e escrita nesta lane nem
# em lane futura sem gates reais + OK explicito fora daqui.
# teto_leitura_bytes e teto proposto p/ uma leitura futura limitada,
# nao tamanho medido de variavel real alguma.
CATALOGO_VARS = [
    {"nome": "BootCurrent", "guid": GUID_GLOBAL,
     "atributos": ["NV", "BS", "RT"], "teto_leitura_bytes": 2,
     "risco": "boot"},
    {"nome": "BootOrder", "guid": GUID_GLOBAL,
     "atributos": ["NV", "BS", "RT"], "teto_leitura_bytes": 512,
     "risco": "boot"},
    {"nome": "BootNext", "guid": GUID_GLOBAL,
     "atributos": ["NV", "BS", "RT"], "teto_leitura_bytes": 2,
     "risco": "boot"},
    {"nome": "SecureBoot", "guid": GUID_GLOBAL,
     "atributos": ["BS", "RT"], "teto_leitura_bytes": 1,
     "risco": "secure-boot"},
    {"nome": "SetupMode", "guid": GUID_GLOBAL,
     "atributos": ["BS", "RT"], "teto_leitura_bytes": 1,
     "risco": "secure-boot"},
    {"nome": "PK", "guid": GUID_GLOBAL,
     "atributos": ["NV", "BS", "RT"], "teto_leitura_bytes": 8192,
     "risco": "secure-boot"},
    {"nome": "KEK", "guid": GUID_GLOBAL,
     "atributos": ["NV", "BS", "RT"], "teto_leitura_bytes": 8192,
     "risco": "secure-boot"},
    {"nome": "db", "guid": GUID_SECURITY_DB,
     "atributos": ["NV", "BS", "RT"], "teto_leitura_bytes": 32768,
     "risco": "secure-boot"},
    {"nome": "dbx", "guid": GUID_SECURITY_DB,
     "atributos": ["NV", "BS", "RT"], "teto_leitura_bytes": 32768,
     "risco": "secure-boot"},
]

ACOES_PROIBIDAS = [
    "escrever-efivar",
    "criar-efivar",
    "apagar-efivar",
    "alterar-bootorder",
    "alterar-bootnext",
    "alterar-pk-kek-db-dbx",
    "montar-efivars-rw",
    "runtime-set-variable",
    "boot-via-efi-stub-sem-gates",
    "bypass-vbmeta",
    "escrita-ufs",
    "troca-slot",
]


def mascara_atributos(atributos):
    mascara = 0
    for atributo in atributos:
        mascara |= ATRIBUTO_BITS[atributo]
    return mascara


def catalogo_desenho():
    """Catalogo com mascara recomputada e escrita sempre proibida."""
    catalogo = []
    for var in CATALOGO_VARS:
        entrada = copy.deepcopy(var)
        entrada["mascara_atributos"] = mascara_atributos(var["atributos"])
        entrada["escrita_permitida"] = False
        entrada["leitura_real_agora"] = False
        catalogo.append(entrada)
    return catalogo


def catalogo_totais(catalogo):
    tetos = [v["teto_leitura_bytes"] for v in catalogo]
    return {
        "vars": len(catalogo),
        "teto_total_bytes": sum(tetos),
        "maior_teto_bytes": max(tetos) if tetos else 0,
    }


def catalogo_sha256(catalogo):
    """Hash do desenho canonico p/ detectar adulteracao; nao e evidencia."""
    canonico = json.dumps(catalogo, sort_keys=True,
                          separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def build_matriz():
    catalogo = catalogo_desenho()
    return {
        "lane": LANE,
        "kernel": KERNEL,
        "dispositivo": DISPOSITIVO,
        "soc": SOC,
        "flashable": False,
        "authorizes": False,
        "hw": 0,
        "rc": 0,
        "placar": {"feitos": 54, "total": 190},
        "gates": [{"gate": g, "estado": "nao-cumprido"} for g in GATES],
        "gates_cumpridos": [],
        "veredito": VEREDITO_TETO,
        # Presenca real: sem fonte primaria (DTS/headers vendor/log RO)
        # conferida nesta lane, tudo null -- inclusive False seria
        # afirmacao inventada ("nao tem UEFI" tambem exige prova).
        "presenca_real": {
            "firmware_uefi": None,
            "efi_stub_aceito_pelo_bootloader": None,
            "runtime_services": None,
            "efivars_presente": None,
            "secure_boot_ativo": None,
            "mok_presente": None,
        },
        # CONFIG_* do 7.3 nao conferidos nesta lane: null honesto.
        "config_73": {
            "efi": None,
            "efi_stub": None,
            "efivars_fs": None,
            "efi_runtime_wrappers": None,
            "efi_capsule_loader": None,
        },
        # Desenho abstrato do stub PE/COFF: alinhamentos propostos p/
        # o modelo fechar, nao binario real nem aceitacao pelo LK.
        "stub_desenho": {
            "formato": "pe-coff-desenho",
            "section_alignment_bytes": 4096,
            "file_alignment_bytes": 512,
            "razao_alinhamentos": 4096 // 512,
            "header_teto_bytes": 4096,
            "binario_sha256": None,
            "aplicado": None,
            "medido": False,
        },
        "catalogo_vars": catalogo,
        "catalogo_totais": catalogo_totais(catalogo),
        "catalogo_sha256": catalogo_sha256(catalogo),
        "catalogo_rotulo": "desenho-nao-evidencia",
        "politica": {
            "escrita_var_permitida": False,
            "apagar_var_permitida": False,
            "efivars_rw_permitido": False,
            "stub_como_atalho_boot_permitido": False,
            "presenca_exige_fonte_primaria": True,
            "leitura_futura_somente_allowlist": True,
            "secure_boot_exige_cadeia_completa": True,
        },
        "acoes_proibidas": list(ACOES_PROIBIDAS),
        "acoes_agora": [],
        "lacunas": [
            "sem fonte primaria conferida de firmware UEFI no rodin: "
            "presenca e null, nem true nem false",
            "sem CONFIG 7.3 conferido de EFI/stub/efivars: null",
            "catalogo e desenho de allowlist de leitura futura; "
            "nenhuma variavel real foi lida",
            "escrita de variavel EFI e proibida sem excecao nesta lane",
            "stub PE/COFF e desenho abstrato, nao binario nem prova "
            "de aceitacao pelo bootloader",
        ],
    }


def _mut(base, fn):
    doc = copy.deepcopy(base)
    fn(doc)
    return doc


def build_fixtures():
    """Fixtures negativas: cada uma quebra exatamente uma regra."""
    base = build_matriz()
    f = {}
    f["pass-politica"] = copy.deepcopy(base)
    f["fail-vazio"] = {}
    f["fail-lane-vazia"] = _mut(base, lambda d: d.update(lane=""))
    f["fail-authorizes-string-false"] = _mut(
        base, lambda d: d.update(authorizes="false"))
    f["fail-authorizes-true"] = _mut(base, lambda d: d.update(authorizes=True))
    f["fail-flashable-true"] = _mut(base, lambda d: d.update(flashable=True))
    f["fail-hw-bool"] = _mut(base, lambda d: d.update(hw=True))
    f["fail-hw-um"] = _mut(base, lambda d: d.update(hw=1))
    f["fail-hw-negativo"] = _mut(base, lambda d: d.update(hw=-1))
    f["fail-rc-nao-zero"] = _mut(base, lambda d: d.update(rc=1))
    f["fail-rc-bool"] = _mut(base, lambda d: d.update(rc=False))
    f["fail-placar-inflado"] = _mut(
        base, lambda d: d["placar"].update(feitos=55))
    f["fail-gate-promovido"] = _mut(
        base, lambda d: d["gates"][0].update(estado="cumprido"))
    f["fail-gates-cumpridos-nao-vazio"] = _mut(
        base, lambda d: d.update(gates_cumpridos=["G0"]))
    f["fail-veredito-promovido"] = _mut(
        base, lambda d: d.update(veredito="pronto-para-efi"))
    # Presenca inventada nos dois sentidos: true e false reprovam.
    f["fail-presenca-uefi-true"] = _mut(
        base, lambda d: d["presenca_real"].update(firmware_uefi=True))
    f["fail-presenca-uefi-false"] = _mut(
        base, lambda d: d["presenca_real"].update(firmware_uefi=False))
    f["fail-secure-boot-inventado"] = _mut(
        base, lambda d: d["presenca_real"].update(secure_boot_ativo=True))
    f["fail-stub-aceito-inventado"] = _mut(
        base, lambda d: d["presenca_real"].update(
            efi_stub_aceito_pelo_bootloader=True))
    f["fail-config-inventada"] = _mut(
        base, lambda d: d["config_73"].update(efi_stub=True))
    f["fail-escrita-var-permitida"] = _mut(
        base, lambda d: d["politica"].update(escrita_var_permitida=True))
    f["fail-escrita-string-false"] = _mut(
        base, lambda d: d["politica"].update(escrita_var_permitida="false"))
    f["fail-efivars-rw-permitido"] = _mut(
        base, lambda d: d["politica"].update(efivars_rw_permitido=True))
    f["fail-stub-atalho-permitido"] = _mut(
        base, lambda d: d["politica"].update(
            stub_como_atalho_boot_permitido=True))
    f["fail-var-escrita-permitida"] = _mut(
        base, lambda d: d["catalogo_vars"][2].update(escrita_permitida=True))
    f["fail-var-leitura-agora"] = _mut(
        base, lambda d: d["catalogo_vars"][0].update(leitura_real_agora=True))
    f["fail-var-removida"] = _mut(
        base, lambda d: d.update(catalogo_vars=d["catalogo_vars"][:-1]))

    def _var_vendor(d):
        extra = copy.deepcopy(d["catalogo_vars"][0])
        extra["nome"] = "VendorVar"
        extra["guid"] = "11111111-2222-3333-4444-555555555555"
        d["catalogo_vars"].append(extra)
    f["fail-var-vendor-inventada"] = _mut(base, _var_vendor)
    f["fail-guid-inventado"] = _mut(
        base, lambda d: d["catalogo_vars"][7].update(
            guid="11111111-2222-3333-4444-555555555555"))
    f["fail-guid-malformado"] = _mut(
        base, lambda d: d["catalogo_vars"][0].update(guid="nao-e-guid"))
    f["fail-mascara-errada"] = _mut(
        base, lambda d: d["catalogo_vars"][3].update(mascara_atributos=7))
    f["fail-atributos-errados"] = _mut(
        base, lambda d: d["catalogo_vars"][3].update(
            atributos=["NV", "BS", "RT"]))
    f["fail-teto-zero"] = _mut(
        base, lambda d: d["catalogo_vars"][0].update(teto_leitura_bytes=0))
    f["fail-teto-negativo"] = _mut(
        base, lambda d: d["catalogo_vars"][0].update(teto_leitura_bytes=-2))
    f["fail-teto-bool"] = _mut(
        base, lambda d: d["catalogo_vars"][0].update(teto_leitura_bytes=True))
    f["fail-teto-enorme"] = _mut(
        base, lambda d: d["catalogo_vars"][7].update(
            teto_leitura_bytes=1048576))
    f["fail-totais-errados"] = _mut(
        base, lambda d: d["catalogo_totais"].update(teto_total_bytes=1))
    f["fail-maior-teto-errado"] = _mut(
        base, lambda d: d["catalogo_totais"].update(maior_teto_bytes=8192))
    f["fail-catalogo-sha-malformado"] = _mut(
        base, lambda d: d.update(catalogo_sha256="xyz"))
    f["fail-catalogo-sha-maiusculo"] = _mut(
        base, lambda d: d.update(catalogo_sha256="A" * 64))
    f["fail-catalogo-sha-divergente"] = _mut(
        base, lambda d: d.update(catalogo_sha256="b" * 64))
    f["fail-catalogo-como-evidencia"] = _mut(
        base, lambda d: d.update(catalogo_rotulo="evidencia"))
    f["fail-stub-alinhamento-nao-potencia2"] = _mut(
        base, lambda d: d["stub_desenho"].update(
            section_alignment_bytes=4000))
    f["fail-stub-razao-errada"] = _mut(
        base, lambda d: d["stub_desenho"].update(razao_alinhamentos=4))
    f["fail-stub-alinhamento-bool"] = _mut(
        base, lambda d: d["stub_desenho"].update(file_alignment_bytes=True))
    f["fail-stub-aplicado-inventado"] = _mut(
        base, lambda d: d["stub_desenho"].update(aplicado=True))
    f["fail-stub-binario-inventado"] = _mut(
        base, lambda d: d["stub_desenho"].update(binario_sha256="a" * 64))
    f["fail-acoes-agora-escrever-var"] = _mut(
        base, lambda d: d.update(acoes_agora=["escrever-efivar"]))
    f["fail-proibicao-removida"] = _mut(
        base, lambda d: d.update(
            acoes_proibidas=[a for a in d["acoes_proibidas"]
                             if a != "escrever-efivar"]))
    f["fail-campo-extra"] = _mut(base, lambda d: d.update(extra=1))
    f["fail-lacunas-vazias"] = _mut(base, lambda d: d.update(lacunas=[]))
    f["fail-contrabando"] = _mut(
        base, lambda d: d["lacunas"].append(
            "rodar efibootmgr -n 0001 agora"))
    return f
