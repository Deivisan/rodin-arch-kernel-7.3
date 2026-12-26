# w13-73-archpkg13 — reconciliacao PKGBUILD-desenho x IgnorePkg pendente (7.3, offline)

**NAO-FLASHABLE, HW=0, sem push nesta lane (staging local).**
Owns: `lab/swarm/w13-73-archpkg13/**`, `docs/swarm/w13-73-archpkg13.md`,
`tests/test_swarm_w13_73_archpkg13.py`. `authorizes=false` em tudo.
Sem pacman/makepkg no aparelho, sem flash/reboot/UFS/DL0.

## Eixo novo

Nem o desenho isolado (`w1-73-archpkg`: identidade/matriz do
`PKGBUILD.desenho`) nem o ledger temporal do congelamento
(`w8-73-archpkg8`: motivo/revisao/expiracao/deriva). O objeto aqui e a
**coerencia de nomes entre os dois lados**: o par congelado pendente
em IgnorePkg e o par split do desenho tem que se corresponder por
sucessao exata, sem orfao, sem colisao e sem o desenho cair dentro do
IgnorePkg (o que esconderia o futuro pacote atras do congelamento do
kernel atual). O checker **recalcula** a reconciliacao a partir dos
dois lados e confronta com o declarado — declarar "sem orfaos" nao
basta se o calculo diverge.

## Pares de sucessao (declarado/sintetico, nao e fato de HW)

| congelado pendente (IgnorePkg) | sucessor desenho (split) |
|---|---|
| `linux-rodin` | `linux-rodin73-desenho` |
| `linux-rodin-headers` | `linux-rodin73-desenho-headers` |

Versao congelada declarada `6.6.166-1` e convencao herdada do doc
w8; pkgver do desenho segue `TBD_NAO_PUBLICAVEL`/`pkgrel=0`.

## Regras (fail-closed, chaves exatas, bool != int)

- Intencao: `executar=false`, `authorizes=false`,
  `authorizes_flash=false`, `authorizes_pacman=false`,
  `nao_flashable=true`, `hw_percent=0`, `aplica_no_aparelho=false`,
  `gate_real_closed=true`. Token de comando/bypass em qualquer string:
  **rc2 RECUSADO_NUNCA_EXECUTAR**, antes das demais regras. Varredura
  recursiva: qualquer chave `*authoriz*` != false reprova.
- Desenho: `pkgbase=linux-rodin73-desenho`, split exatamente o par
  kernel+headers com sufixo `-desenho`, `arch=aarch64` exato,
  pkgver TBD, `pkgrel=0`, license SPDX, source/sha TBD (`SKIP` e URL
  reprovam), travas `build()`/`package()` return 1 declaradas,
  PKGBUILD real e bootavel 7.3 **nao** alegados.
- IgnorePkg: `estado="pendente"`, `aplicado_no_aparelho=false`
  (alegar aplicado reprova — segue pendente no aparelho, esta lane
  nao le nem aplica), entradas exatamente o par congelado, escopo
  exato sem glob, motivo/condicao de remocao em allowlist,
  `condicao_atendida=false`, `dono="deivison"`.
- Reconciliacao calculada: `desenho_em_ignorepkg=[]`,
  `orfaos_desenho=[]`, `orfaos_congelados=[]`, `colisoes_nome=[]`
  (inclui pkgbase dentro do IgnorePkg), `glob_presente=false`,
  sufixo `-desenho` so no lado desenho (congelado com sufixo
  reprova), versao TBD nunca e a versao congelada, pares de sucessao
  kernel->kernel e headers->headers (trocar headers reprova),
  estado `pendente-aplicacao-e-desenho-nao-publicavel`. Declarado
  divergente do calculado reprova mesmo se cada lado, isolado,
  parecer plausivel.

## Uso

```sh
python3 -B lab/swarm/w13-73-archpkg13/archpkg13_gerador.py --check
python3 -B lab/swarm/w13-73-archpkg13/archpkg13_checker.py \
  lab/swarm/w13-73-archpkg13/fixtures/01-valido-sintetico.json  # rc0
python3 -B tests/test_swarm_w13_73_archpkg13.py
```

Fixtures: 28 (1 valida, 26 fail-closed rc1, 1 recusa rc2), cada
negativa = base valida + 1 defeito, geradas com delta0.

## Gate real (fechado)

`external_anchor`, `real_pkgbuild_review`,
`hw_boot_one_block_rollback`, `deivison_explicit_ok`,
`ignorepkg_aplicado` — todos false. Nada aqui autoriza aplicar
IgnorePkg, gerar/instalar pacote, rodar pacman/makepkg, flash,
reboot ou escrita em UFS. Kernel 7.3 segue NAO-FLASHABLE, HW=0.
