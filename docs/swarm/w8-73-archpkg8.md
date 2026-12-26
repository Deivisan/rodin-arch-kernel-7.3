# w8-73-archpkg8 — ledger IgnorePkg/HoldPkg e deriva (kernel 7.3, offline)

**NAO-FLASHABLE, HW=0, sem push nesta lane (staging local).**
Owns: `lab/swarm/w8-73-archpkg8/**`, `docs/swarm/w8-73-archpkg8.md`,
`tests/test_swarm_w8_73_archpkg8.py`. `authorizes=false` em tudo.

## Eixo novo

O IgnorePkg segue **pendente no aparelho**: esta lane nao aplica, nao le
o aparelho e nao roda pacman vivo. O objeto auditado e a **governanca
temporal do congelamento** — ledger declarado de entradas
IgnorePkg/HoldPkg com motivo, revisao, expiracao e condicao de remocao,
confrontado com um snapshot declarado/sintetico para calcular a
**deriva** (desejado x observado). Diferente das lanes anteriores:
`w1-73-archpkg` desenha o PKGBUILD, `w1-73-pac` audita a receita
(PKGBUILD/.SRCINFO/artefatos) e `w3-73-pac3` audita o plano de
transacao. La, `linux-rodin` em IgnorePkg reprova na transacao porque
travaria o upgrade em silencio; aqui o congelamento so e aceito como
declaracao **temporaria e explicita** — com prazo, dono e condicao de
remocao — e mesmo assim nada e aplicado: a deriva valida e exatamente
"pendente-aplicacao".

## Regras (fail-closed, chaves exatas, bool != int)

- Intencao: `executar=false`, `authorizes=false`,
  `authorizes_flash=false`, `nao_flashable=true`, `operacao="auditar"`,
  `hw_percent=0`, `gate_real_closed=true`, `aplica_no_aparelho=false`.
  Token de comando/bypass (`pacman -S`, `-Syu`, `--noconfirm`,
  `makepkg`, `sed -i`, `fastboot flash`, `/dev/block`, ...) em qualquer
  string: **rc2 RECUSADO_NUNCA_EXECUTAR**, antes das demais regras.
  Varredura recursiva: qualquer chave `*authoriz*` != false reprova.
- Aparelho declarado: MT6899/`rodin`, `arch=aarch64` exato, kernel em
  execucao 6.6.x (heranca provada, nao prova do 7.3), alvo `7.3`,
  `ignorepkg_aplicado_no_aparelho=false` e
  `estado_ignorepkg="pendente"` — alegar aplicado reprova.
- Ledger (1..8, canonico por tipo+pacote, sem duplicado): pacote em
  allowlist, `escopo="exato"` (sem glob/grupo), motivo e condicao de
  remocao em allowlist, `condicao_atendida=false` (condicao atendida
  alegada reprova), `dono="deivison"`.
- Tempo (relativo a `data_referencia` declarada, nunca ao relogio):
  revisao em [ref, ref+90d], expiracao > revisao e <= ref+180d.
  Congelamento longo/permanente e o silencio que esta lane proibe.
- Par kernel/headers: `linux-rodin` e `linux-rodin-headers` congelam
  juntos, com mesmo motivo/revisao/expiracao/condicao e
  `versao_congelada=<kernel em execucao>-<rel>`. Um sem o outro, ou
  versao divergente, reprova. HoldPkg, se presente, e exatamente
  {`glibc`, `pacman`}.
- Observado declarado: `fonte="sintetico-declarado"` (leitura viva nao
  e prova nem escopo), idade 0..30d, sha256 do pacman.conf declarado
  (64 hex, `SKIP` reprova), `SigLevel` em allowlist (`Never` reprova),
  listas canonicas.
- Deriva: calculado = IgnorePkg do ledger menos o observado. Valido
  somente com observado sem nenhum IgnorePkg (pendente de verdade),
  sem extras nao declarados, HoldPkg observado igual ao ledger e
  `deriva_declarada.pendentes` igual ao calculado, estado
  `pendente-aplicacao`. Aplicacao parcial ou total alegada no snapshot
  reprova: sem verificacao no aparelho, nao se afirma estado dele.

## Convencoes declaradas (nao sao fato de HW)

Datas, versao congelada `6.6.166-1`, sha256 sintetico de rotulo e o
snapshot sao convencao desta lane para auditoria offline — nao afirmam
o pacman.conf real do aparelho nem que algo tenha sido aplicado.

## Uso

```sh
python3 -B lab/swarm/w8-73-archpkg8/archpkg8_gerador.py --check
python3 -B lab/swarm/w8-73-archpkg8/archpkg8_checker.py \
  lab/swarm/w8-73-archpkg8/fixtures/01-valido-sintetico.json   # rc0
python3 -B tests/test_swarm_w8_73_archpkg8.py
```

Fixtures: 32 (1 valida, 28 fail-closed rc1, 3 recusas rc2), cada
negativa = base valida + 1 defeito, geradas com delta0.

## Gate real (fechado)

`external_anchor`, `real_pkgbuild_review`,
`hw_boot_one_block_rollback`, `deivison_explicit_ok` — todos false.
Nada aqui autoriza aplicar IgnorePkg, rodar pacman, instalar, flash,
reboot ou escrita em UFS.
