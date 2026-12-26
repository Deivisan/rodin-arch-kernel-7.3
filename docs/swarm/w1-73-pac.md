# w1-73-pac — checker pacman/Arch fail-closed (kernel 7.3, offline)

**NAO-FLASHABLE, HW=0%, sem push nesta lane (staging local).**
Owns: `lab/swarm/w1-73-pac/**`, `docs/swarm/w1-73-pac.md`,
`tests/test_swarm_w1_73_pac.py`.

## O que audita

Manifesto JSON declarado (schema `w1-73-pac/manifesto-v1`) de um
futuro pacote Arch `linux-rodin` 7.3/aarch64, antes de qualquer
PKGBUILD real existir. Nao e o simulador IgnorePkg/HoldPkg das lanes
6.6: aqui o objeto e a **receita do pacote** (PKGBUILD + .SRCINFO +
artefatos instalados), nao o estado do sistema.

Regras (todas fail-closed, chaves exatas em todo nivel, bool != int):

- Intencao: `executar=false`, `authorizes_flash=false`,
  `nao_flashable=true`, `operacao="auditar"`, `hw_percent=0`,
  `gate_real_closed=true`. Desvio ou token de comando perigoso
  (`pacman -S`, `-Syu`, `makepkg`, `fastboot`, `dd if=`,
  `/dev/block`, ...) em qualquer string: **rc2
  RECUSADO_NUNCA_EXECUTAR**, antes das demais regras.
- Identidade: `pkgname` em {linux-rodin, linux-rodin-headers},
  `pkgver` 7.3[.x], `pkgrel` 1..99, `epoch>=0`, `arch=["aarch64"]`
  exato (nem `any`, nem x86_64 junto).
- `.SRCINFO` espelha o PKGBUILD campo a campo; `pkgbase=linux-rodin`.
- Licenca GPL-2.0-only/or-later; depends/makedepends em allowlist,
  sem duplicado, com `kmod`+`mkinitcpio` obrigatorios.
- `provides=["linux=<pkgver>"]`, `conflicts=["linux"]`,
  `replaces=[]` (replaces trocaria o kernel do sistema em silencio
  num upgrade futuro; nem audita).
- Sources: sem http claro, sem shell-meta, sem traversal; `git+`
  so com `#commit=<40 hex>`; `sha256sums` mesma quantidade, 64 hex
  minusculo — `SKIP` nunca.
- `backup`/`options`/`install`/`hooks` em allowlist declarada;
  `!strip` obrigatorio (modulos de kernel nao se stripam).
- Kernel: versao comeca no pkgver, `localversion=-rodin`,
  `config_sha256` 64 hex, DTBs `*.dtb` com um `*rodin*`,
  `modules_dir=/usr/lib/modules/<versao>-rodin`,
  `imagem=vmlinuz-linux-rodin`.
- Artefatos: prefixos /boot, /usr/lib/modules, /usr/share/doc,
  /etc/mkinitcpio.d; sem traversal/duplicado; exatamente 1 kernel em
  `/boot/vmlinuz-linux-rodin`; todo DTB declarado tem artefato em
  `/boot/dtbs/` e vice-versa; modulos dentro do modules_dir;
  sha256 64 hex; modo octal `0xxx`, kernel/DTB `0644` (sem setuid,
  sem 0777 no boot).

## Convencoes declaradas (nao sao fato de HW)

Caminhos `/boot/vmlinuz-linux-rodin`, `/boot/dtbs/<dtb>`, preset
`etc/mkinitcpio.d/linux-rodin.preset`, hook `90-linux-rodin.hook` e
DTB `mt6899-rodin.dtb` da fixture sao convencao desta lane para
auditoria offline — nao afirmam layout de boot do rodin nem que um
PKGBUILD real exista. Revisao real entra no gate abaixo.

## Uso

```sh
python3 -B lab/swarm/w1-73-pac/w1_73_pac_gerador.py --check
python3 -B lab/swarm/w1-73-pac/w1_73_pac_checker.py \
  lab/swarm/w1-73-pac/fixtures/01-valido.json   # rc0
python3 -B tests/test_swarm_w1_73_pac.py        # 18 testes
```

Fixtures: 44 (1 valida, 6 recusas rc2, 37 fail-closed rc1), cada
negativa = base valida + 1 defeito, geradas com delta0.

## Gate real (fechado)

`external_anchor`, `real_pkgbuild_review`,
`hw_boot_one_block_rollback`, `deivison_explicit_ok`. Nada aqui
autoriza build de pacote, instalacao, flash, reboot ou escrita em
UFS; pacman vivo nunca e executado por esta lane.
