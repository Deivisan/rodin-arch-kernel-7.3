"""Modelo declarado w13-73-archpkg13 (offline, NAO-FLASHABLE, HW=0).

Convencoes herdadas dos docs w1/w8 archpkg: pkgbase de desenho
linux-rodin73-desenho (+headers), IgnorePkg pendente para o par
linux-rodin{,-headers}, versao congelada declarada 6.6.166-1.
Nada aqui afirma estado real do aparelho nem autoriza pacman/flash.
"""
import copy

PKGBASE_DESENHO = "linux-rodin73-desenho"
SPLIT_DESENHO = ["linux-rodin73-desenho", "linux-rodin73-desenho-headers"]
ENTRADAS_IGNOREPKG = ["linux-rodin", "linux-rodin-headers"]
MOTIVO = "congelar-kernel-66-provado-ate-73-provado"
CONDICAO_REMOCAO = "kernel-73-bootavel-provado-e-ok-deivison"
ESTADO_RECONCILIACAO = "pendente-aplicacao-e-desenho-nao-publicavel"


def sucessor_desenho(congelado):
    """Mapa de sucessao: linux-rodin[-headers] -> linux-rodin73-desenho[-headers]."""
    if congelado == "linux-rodin":
        return "linux-rodin73-desenho"
    if congelado == "linux-rodin-headers":
        return "linux-rodin73-desenho-headers"
    return None


def spec_valida():
    return copy.deepcopy({
        "intencao": {
            "executar": False,
            "authorizes": False,
            "authorizes_flash": False,
            "authorizes_pacman": False,
            "nao_flashable": True,
            "hw_percent": 0,
            "operacao": "reconciliar-desenho-ignorepkg",
            "aplica_no_aparelho": False,
            "gate_real_closed": True,
        },
        "desenho": {
            "pkgbase": PKGBASE_DESENHO,
            "split": list(SPLIT_DESENHO),
            "arch": "aarch64",
            "pkgver": "TBD_NAO_PUBLICAVEL",
            "pkgrel": 0,
            "license": "GPL-2.0-only WITH Linux-syscall-note",
            "source": "TBD-sem-url",
            "sha256sums": "TBD",
            "build_trava_return1": True,
            "package_trava_return1": True,
            "pkgbuild_real_presente": False,
            "kernel_73_bootavel_provado": False,
        },
        "ignorepkg_pendente": {
            "estado": "pendente",
            "aplicado_no_aparelho": False,
            "entradas": list(ENTRADAS_IGNOREPKG),
            "escopo": "exato",
            "motivo": MOTIVO,
            "condicao_remocao": CONDICAO_REMOCAO,
            "condicao_atendida": False,
            "dono": "deivison",
            "versao_congelada": "6.6.166-1",
        },
        "reconciliacao": {
            "pares_sucessao": [
                {"congelado": "linux-rodin",
                 "sucessor_desenho": "linux-rodin73-desenho"},
                {"congelado": "linux-rodin-headers",
                 "sucessor_desenho": "linux-rodin73-desenho-headers"},
            ],
            "desenho_em_ignorepkg": [],
            "orfaos_desenho": [],
            "orfaos_congelados": [],
            "colisoes_nome": [],
            "glob_presente": False,
            "sufixo_desenho_preservado": True,
            "versao_tbd_congelada": False,
            "estado": ESTADO_RECONCILIACAO,
        },
        "gate_real": {
            "external_anchor": False,
            "real_pkgbuild_review": False,
            "hw_boot_one_block_rollback": False,
            "deivison_explicit_ok": False,
            "ignorepkg_aplicado": False,
        },
    })
