#!/usr/bin/env python3
"""Checker fail-closed w1-73-archpkg: PKGBUILD desenho kernel 7.3 rodin.

NAO-FLASHABLE, HW0, authorizes=false sempre. Valida spec.json e o texto
de um PKGBUILD de desenho SEM nunca executar/sourcear esse texto (parse
estatico apenas): makepkg/pacman/mkinitcpio/flash nunca sao autorizados
nem rodados aqui. Qualquer *authorizes/*_authorized != False, celula/gate
aprovado, pkgver/checksum/assinatura inventados, SKIP, arch != aarch64,
source com URL, comando perigoso ou PKGBUILD sem trava fail-closed
(build/package retornando 1) => FAIL.
avaliar_etapa e descritivo: authorizes=False sempre.
"""
import json, re, sys
from pathlib import Path

ETAPAS = ["identidade-pkgbase", "source-integridade", "build-desenho",
          "package-imagem", "package-headers-dtb", "install-hooks"]
GATES = ["kernel-73-bootavel", "source-real-checksum", "config-73-fechada",
         "dtb-rodin-73", "toolchain-aarch64", "assinatura-pacote",
         "ok-explicito-hw"]
PRECEDENCIA = [("identidade-pkgbase", "source-integridade"),
               ("source-integridade", "build-desenho"),
               ("build-desenho", "package-imagem"),
               ("build-desenho", "package-headers-dtb"),
               ("package-imagem", "install-hooks"),
               ("package-headers-dtb", "install-hooks")]
ESTADOS_CELULA = {"B", "P"}
ESTADOS_GATE = {"bloqueado", "pendente"}
# Tokens proibidos fora de comentario num PKGBUILD de desenho: nada que
# baixe, instale, grave dispositivo ou execute fora do $pkgdir desenho.
TOKENS_PROIBIDOS = ["sudo", "pacman", "makepkg", "fastboot", "mkfs",
                    "reboot", "curl", "wget", "eval", "systemctl",
                    "depmod", "mkinitcpio", "chmod", "/dev/", "dd ",
                    "flash", "source ", "setuid", "4755", "http://",
                    "https://", "git+", "SKIP"]


def _varrer_authorizes(obj, caminho="$"):
    erros = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if (k.endswith("authorizes") or k.endswith("_authorized")) and v is not False:
                erros.append(f"{caminho}.{k} != false")
            erros += _varrer_authorizes(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            erros += _varrer_authorizes(v, f"{caminho}[{i}]")
    return erros


def validar(spec):
    e = []
    if spec.get("lane") != "w1-73-archpkg" or spec.get("kernel") != "7.3":
        e.append("lane/kernel divergente")
    if spec.get("nao_flashable") is not True or spec.get("hw") != "HW0":
        e.append("nao_flashable/HW0 ausente")
    e += _varrer_authorizes(spec)

    her = spec.get("realidade_herdada", {})
    if her.get("pkgbuild_73_presente_no_repo") is not False:
        e.append("PKGBUILD 7.3 alegado presente no repo sem prova")
    if her.get("kernel_73_bootavel_provado") is not False:
        e.append("kernel 7.3 alegado bootavel sem prova HW")
    if her.get("heranca_66_como_prova_73") is not False:
        e.append("heranca 6.6 usada como prova 7.3")
    if her.get("pacote_publicado") is not False:
        e.append("pacote alegado publicado")

    ident = spec.get("identidade_desenho", {})
    if ident.get("pkgbase") != "linux-rodin73-desenho":
        e.append("pkgbase fora do desenho linux-rodin73-desenho")
    if ident.get("arch") != ["aarch64"]:
        e.append("arch nao e exatamente [aarch64] (x86_64/any proibidos)")
    if ident.get("pkgver") is not None or ident.get("pkgrel") is not None \
            or ident.get("epoch") is not None:
        e.append("pkgver/pkgrel/epoch inventado (esperado null/TBD)")
    if ident.get("license") != ["GPL-2.0-only WITH Linux-syscall-note"]:
        e.append("license fora do SPDX do kernel desenho")
    if ident.get("split_packages") != ["linux-rodin73-desenho",
                                       "linux-rodin73-desenho-headers"]:
        e.append("split packages divergentes do desenho")

    fonte = spec.get("source_integridade", {})
    if fonte.get("source_tipo") != "tbd-sem-url":
        e.append("source com URL/origem inventada")
    if fonte.get("sha256sums") != [None]:
        e.append("sha256sums inventado (esperado [null]/TBD)")
    if fonte.get("skip_checksum") is not False:
        e.append("SKIP de checksum proibido")
    if fonte.get("assinatura") is not None:
        e.append("assinatura inventada (esperado null/TBD)")
    if fonte.get("config_73_fechada") is not False:
        e.append("config 7.3 alegada fechada")
    if fonte.get("dtb_rodin_73_presente") is not False:
        e.append("DTB rodin 7.3 alegado presente sem prova")

    trava = spec.get("trava_pkgbuild", {})
    if trava.get("build_retorna_erro") is not True \
            or trava.get("package_retorna_erro") is not True:
        e.append("PKGBUILD desenho sem trava fail-closed build/package")
    if trava.get("makepkg_executado") is not False \
            or trava.get("pacman_executado") is not False \
            or trava.get("mkinitcpio_executado") is not False:
        e.append("makepkg/pacman/mkinitcpio alegado executado")
    if trava.get("instala_fora_pkgdir") is not False:
        e.append("instalacao fora do $pkgdir desenho")
    if trava.get("escreve_boot_ou_ufs") is not False:
        e.append("escrita em /boot/UFS no desenho")

    ordem = spec.get("ordem_etapas", [])
    if sorted(ordem) != sorted(ETAPAS) or len(ordem) != len(ETAPAS):
        e.append("ordem_etapas nao e permutacao das etapas")
    else:
        pos = {f: i for i, f in enumerate(ordem)}
        for a, b in PRECEDENCIA:
            if pos[a] >= pos[b]:
                e.append(f"precedencia quebrada: {a} !< {b}")
        if spec.get("ordem_desfazer") != list(reversed(ordem)):
            e.append("desfazer nao e inversa exata")

    etapas = spec.get("etapas", [])
    if [f.get("id") for f in etapas] != ETAPAS:
        e.append("etapas divergentes/fora de ordem")
    for f in etapas:
        if f.get("estado") != "somente-desenho" or f.get("executada") is not False \
                or f.get("publica_pacote") is not False:
            e.append(f"etapa {f.get('id')} nao e somente-desenho inerte")

    gates = spec.get("gates", [])
    if [g.get("id") for g in gates] != GATES:
        e.append("gates divergentes/fora de ordem")
    for g in gates:
        if g.get("estado") not in ESTADOS_GATE:
            e.append(f"gate {g.get('id')} estado proibido: {g.get('estado')}")

    matriz = spec.get("matriz_etapa_gate", {})
    if sorted(matriz) != sorted(ETAPAS):
        e.append("matriz: linhas divergentes")
    for f in ETAPAS:
        linha = matriz.get(f, {})
        if sorted(linha) != sorted(GATES):
            e.append(f"matriz[{f}]: colunas incompletas/duplicadas")
            continue
        for g in GATES:
            if linha[g].get("estado") not in ESTADOS_CELULA:
                e.append(f"celula {f}x{g} aprovada/proibida")

    ev = spec.get("evidencia", {})
    if ev.get("sintetica_como_prova") is not False \
            or ev.get("build_alegado") is not False \
            or ev.get("pacote_gerado_alegado") is not False:
        e.append("evidencia sintetica/build/pacote alegado")
    return e


def validar_pkgbuild(texto):
    """Parse estatico do PKGBUILD desenho. Nunca executa/sourcea o texto."""
    e = []
    if "NAO-FLASHABLE" not in texto or "authorizes=false" not in texto:
        e.append("PKGBUILD sem marcador NAO-FLASHABLE/authorizes=false")
    # Remove comentarios para a varredura de comandos.
    codigo = "\n".join(l.split("#", 1)[0] for l in texto.splitlines())
    # Ancorado nas duas pontas ([ \t]*, nao \s* que cruza linha) e unico:
    # existencia sem unicidade deixa a 2a atribuicao (a que o bash usa)
    # livre; sem ancora final, pkgver=TBD$(...) passava como TBD.
    for var, padrao, msg in (
            ("pkgbase", r"^pkgbase=linux-rodin73-desenho[ \t]*$",
             "pkgbase nao e linux-rodin73-desenho"),
            ("arch", r"^arch=\('aarch64'\)[ \t]*$",
             "arch nao e exatamente ('aarch64')"),
            ("pkgver", r"^pkgver=TBD(_NAO_PUBLICAVEL)?[ \t]*$",
             "pkgver concreto/inventado (esperado TBD)"),
            ("pkgrel", r"^pkgrel=0[ \t]*$",
             "pkgrel nao e 0 (desenho nao-publicavel)"),
            ("sha256sums", r"^sha256sums=\('TBD'\)[ \t]*$",
             "sha256sums nao e ('TBD') desenho")):
        if len(re.findall(rf"^{var}=", codigo, re.M)) != 1 \
                or not re.search(padrao, codigo, re.M):
            e.append(msg)
    if "GPL-2.0-only WITH Linux-syscall-note" not in codigo:
        e.append("license SPDX do kernel ausente")
    for tok in TOKENS_PROIBIDOS:
        if tok in codigo:
            e.append(f"token proibido no PKGBUILD desenho: {tok.strip()}")
    # Trava fail-closed: build() e package() existem e retornam 1, e
    # nenhum comando real de build/install roda no desenho.
    for funcao in ("build", "package"):
        # Definicao unica em qualquer forma bash (build(), build (),
        # function build): regex so na 1a deixava redefinicao livre, e
        # o bash usa a ultima. Trava e linha exata 'return 1' e unico
        # return do corpo: substring aceitava echo "return 1"/return 0
        # e return 0 antes da trava (codigo morto).
        defs = re.findall(
            rf"^[ \t]*(?:function[ \t]+)?{funcao}\b[ \t]*(?:\(\))?[ \t]*\{{",
            codigo, re.M)
        m = re.search(rf"^{funcao}\(\)[ \t]*\{{\n(.*?)^\}}",
                      codigo, re.M | re.S)
        if len(defs) != 1 or not m:
            e.append(f"{funcao}() ausente ou redefinida")
        elif [l.strip() for l in
              re.findall(r"^[ \t]*return\b.*$", m.group(1), re.M)] \
                != ["return 1"]:
            e.append(f"{funcao}() sem trava return 1")
    # Comando em qualquer posicao de comando, nao so inicio de linha:
    # '; make', '&& install', '$(cp ...)' escapavam do ^\s*.
    for cmd in ("make", "install", "cp", "mv", "ln", "mkdir"):
        if re.search(rf"(?:^|[;&|]|\$\(|`)[ \t]*{cmd}\b", codigo, re.M):
            e.append(f"comando real no desenho: {cmd}")
    # Destino absoluto fora de $pkgdir (ex.: /boot, /usr) proibido.
    if re.search(r"(?<![\w$\"'])/(boot|usr|etc|var)/", codigo):
        e.append("destino absoluto fora do $pkgdir desenho")
    return e


def avaliar_etapa(spec, etapa, gates_descritos=()):
    """Descritivo apenas. Mesmo com todos os gates descritos: authorizes=False."""
    if etapa not in ETAPAS:
        return {"etapa": etapa, "estado": "desconhecida", "authorizes": False}
    linha = spec.get("matriz_etapa_gate", {}).get(etapa, {})
    bloqueios = [g for g in GATES if linha.get(g, {}).get("estado") == "B"]
    pendentes = [g for g in GATES if g not in gates_descritos]
    return {"etapa": etapa, "estado": "somente-desenho",
            "bloqueios": bloqueios, "pendentes": pendentes,
            "authorizes": False, "makepkg_authorized": False,
            "pacman_authorized": False, "flash_authorized": False}


def main(argv):
    alvo = Path(argv[1]) if len(argv) > 1 else Path(__file__).with_name("spec.json")
    if alvo.name.startswith("PKGBUILD"):
        erros = validar_pkgbuild(alvo.read_text(encoding="utf-8"))
    else:
        erros = validar(json.loads(alvo.read_text(encoding="utf-8")))
    if erros:
        print(f"FAIL {alvo.name}: " + "; ".join(erros))
        return 1
    print(f"PASS {alvo.name}: desenho PKGBUILD 7.3 fail-closed, authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
