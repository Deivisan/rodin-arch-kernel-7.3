# w1-73-archpkg — PKGBUILD desenho kernel 7.3 rodin (NAO-FLASHABLE, HW0)

Lane offline de desenho + checker fail-closed. Não compila, não gera
pacote, não instala e não publica nada: sem makepkg/pacman/mkinitcpio
reais, sem flash/reboot/UFS/DL0. `authorizes=false` em tudo, sempre.
Sem push.

## Realidade herdada (não é prova 7.3)

- Repo 7.3 conferido na raiz/`lab`/`scripts`: **sem PKGBUILD** —
  `pkgbuild_73_presente_no_repo=false`. Este desenho não finge que já
  existe empacotamento Arch do 7.3.
- Kernel 7.3 segue **NAO-FLASHABLE**, sem prova de boot em HW
  (`kernel_73_bootavel_provado=false`); 6.6.166-v2 em HW é herança,
  `heranca_66_como_prova_73=false`, sintético nunca como prova.
- Sem source real pinado, sem config 7.3 fechada, sem DTB rodin 7.3
  provado, sem chave de assinatura: tudo TBD/null, nunca inventado.
  `SKIP` de checksum é proibido.

## Identidade do desenho

`PKGBUILD.desenho` (em `lab/swarm/w1-73-archpkg/`): `pkgbase=
linux-rodin73-desenho` (sufixo `-desenho` obrigatório), split
`linux-rodin73-desenho` + `linux-rodin73-desenho-headers`,
`arch=('aarch64')` exatamente (x86_64/`any` = FAIL),
`pkgver=TBD_NAO_PUBLICAVEL`, `pkgrel=0` (não-publicável; na spec
pkgver/pkgrel/epoch = null), `license=('GPL-2.0-only WITH
Linux-syscall-note')`, `source=('TBD-sem-url')`,
`sha256sums=('TBD')`. **Trava fail-closed no próprio desenho:**
`build()` e `package()` só imprimem o marcador e dão `return 1` —
mesmo se alguém rodar makepkg nele por engano, ele recusa. O checker
valida o texto estaticamente, **sem executar/sourcear** o PKGBUILD.

## Ordem de desenho

1. `identidade-pkgbase` — pkgbase/arch/license/split, pkgver TBD.
2. `source-integridade` — source+sha256+assinatura TBD, sem SKIP.
3. `build-desenho` — `build()` com trava `return 1`, nada compilado.
4. `package-imagem` — `package()` imagem com trava, nada instalado.
5. `package-headers-dtb` — headers+DTB desenho, DTB não provado.
6. `install-hooks` — preset/.install desenho, mkinitcpio nunca roda.

Desfazer na inversa exata. Fora de escopo: makepkg real, pacman,
mkinitcpio real, publicar pacote/AUR, assinar, flash/reboot/UFS/DL0,
escrita em `/boot` ou fora do `$pkgdir`, push.

## Matriz etapa × gate (42 celulas, authorizes=false)

Estado: `B` = bloqueado, `P` = pendente. Nenhuma célula aprovada;
matriz incompleta ou célula aprovada = FAIL no checker. Fonte
verificável: `lab/swarm/w1-73-archpkg/spec.json:matriz_etapa_gate`.

| etapa \ gate | kernel-73-bootavel | source-real-checksum | config-73-fechada | dtb-rodin-73 | toolchain-aarch64 | assinatura-pacote | ok-explicito-hw |
|---|---|---|---|---|---|---|---|
| identidade-pkgbase | B | P | P | P | P | P | B |
| source-integridade | B | B | P | P | P | B | B |
| build-desenho | B | B | B | P | B | P | B |
| package-imagem | B | B | B | B | P | P | B |
| package-headers-dtb | B | B | P | B | P | P | B |
| install-hooks | B | P | P | B | P | B | B |

Leitura: kernel 7.3 não-bootável e OK-HW bloqueiam as seis etapas;
build acumula source/config/toolchain bloqueados; imagem é a etapa
mais bloqueada (só toolchain/assinatura pendentes, resto B). Identidade
é a menos bloqueada e mesmo ela segue somente-desenho.

## Checker, fixtures e testes

`checker.py` valida a spec (varredura recursiva de `*authorizes`/
`*_authorized != false`; realidade herdada sem PKGBUILD/bootável/
pacote alegados; identidade travada; sha/assinatura null, SKIP
proibido; trava build/package; precedências e desfazer inverso;
etapas somente-desenho inertes; gates pendente/bloqueado; matriz 6×7
só B/P; sintético/build/pacote nunca como prova) **e** o texto do
`PKGBUILD.desenho` (marcador NAO-FLASHABLE/authorizes=false, pkgbase
`-desenho`, arch aarch64 exato, pkgver TBD, pkgrel 0, sha TBD sem
SKIP, license SPDX, tokens proibidos fora de comentário — sudo,
pacman, makepkg, mkinitcpio, curl/wget, URL, `/dev/`, etc. —,
`return 1` em build/package, nenhum make/install/cp real, nenhum
destino absoluto fora do `$pkgdir`). `avaliar_etapa` é descritivo:
mesmo com os 7 gates descritos, `authorizes=false`.

27 fixtures (1 PASS + 26 FAIL): authorizes/makepkg/flash true, pkgver/
pkgrel/sha/assinatura inventados, arch x86_64/`any`, pkgbase sem
`-desenho`, licença errada, SKIP, source com URL, config fechada/DTB
alegados, sem trava de build, makepkg executado, escrita em /boot,
célula/gate aprovados, matriz incompleta, ordem quebrada, herança/
bootável/sintético/pacote-gerado como prova. Testes em
`tests/test_swarm_w1_73_archpkg.py` (fixtures, 17 mutações de texto do
PKGBUILD, matriz, combinações de gates 2^7 por etapa, doc).

Zero merge/delete/force/flash/reboot/UFS/DL0/makepkg/pacman/escrita
rodin; sem push.
