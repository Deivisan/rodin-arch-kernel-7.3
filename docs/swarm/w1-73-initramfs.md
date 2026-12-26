# w1-73-initramfs — initramfs / early boot (kernel 7.3, rodin/MT6899)

**Veredito: NAO-FLASHABLE. HW=0, `flashable=false`,
`authorizes_flash=false`, `executes_hardware=false`.** Lane de desenho
offline: nenhum initramfs foi gerado, nenhum boot foi provado e nada
aqui autoriza flash, reboot, escrita em UFS/GPT ou playback DL0.
Sem push nesta lane (staging isolado).

## Por que esta lane existe

No boot Arch do rodin, o kernel 7.3 precisa de um early userspace que:
(1) traga console cedo p/ diagnóstico, (2) suba o armazenamento UFS e
descubra o bloco do root, (3) carregue os módulos/firmware que não
estão builtin, (4) monte o root filesystem e (5) faça switch-root p/
o init real. Se qualquer elo falta, o boot morre antes do root — e
sem console, morre em silêncio. Esta lane fixa o contrato desse
desenho e o checker que impede afirmar elo sem evidência.

## Estado honesto (manifest.json)

Tudo desconhecido/não verificado: builder `undecided`, formato e
compressão `unknown`, nenhum arquivo gerado (sha/size/entradas
`null`), `kernel_modules_status=unknown`, `root_device=null`,
`root_fstype=unknown`, 7 componentes `unknown`, init `undecided`.
Só o G0 (inventário) passa offline. Score: **8% offline / HW=0**
(fórmula abaixo). Fixtures `pass-sintetico-*` são sintéticas
(hash `aaa…`, PARTUUID de exemplo) e provam só a lógica do checker,
não fatos do rodin.

## Decisões de desenho travadas no checker

- **Formato**: só `cpio-newc` (formato de initramfs do kernel);
  initrd ext2 legado não vale. Compressão ∈
  `none/gzip/xz/zstd/lz4`, verificada exige formato definido.
- **Arquivo gerado**: sha256 + tamanho + nº de entradas juntos ou
  todos `null`; afirmar arquivo exige builder **e** compressão
  verificados offline. Sanidade física: tamanho ≥ entradas × 110 B
  (cabeçalho cpio newc por entrada).
- **Root estável**: `root_device` só como `PARTUUID=`/`UUID=` (UUID
  válido) ou `LABEL=` — `/dev/sdXN` e by-name inventado reprovam,
  porque enumeração de bloco não é contrato. Afirmar root ou
  `root_fstype` (ext4/f2fs/erofs) exige fonte primária verificada
  (DTS/headers vendor/tabela de partições real), nunca chute.
- **Builder × init coerentes**: mkinitcpio→`mkinitcpio-init`,
  dracut→`dracut-init`/`systemd`, busybox-manual→`busybox-init`.
  Builder ou init `undecided` não pode estar `verified-offline`.
- **Módulos**: `builtin-only` ou `modules-included` são afirmações
  (exigem G3); `modules-included` exige `modules-load` verificado e
  arquivo plausível (≥5 entradas); `modules-missing` contradiz
  `modules-load` verificado.
- **Switch-root** verificado sem `root_device` em fonte primária
  reprova: não se troca p/ um root que não se sabe onde está.

## Componentes (7)

`console`, `ufs-storage`, `block-discovery`, `root-filesystem`,
`modules-load`, `firmware-load`, `switch-root`. Status ∈
`unknown/blocked/verified-offline`; verificado exige ≥1 evidência
`rc=0` **com sha256** (kinds dts/header/primary-source sempre com
hash). Evidência é caminho relativo limpo; IP literal, caminho de
home, segredo e `.pyc` em qualquer string reprovam.

## Gates G0–G5 (ordem fixa, sem pular)

| Gate | Nome | Pass offline exige |
|---|---|---|
| G0 | inventory | evidência rc=0 |
| G1 | format-builder-compression | builder verificado + cpio-newc + compressão verificada + arquivo (sha/size/entradas) |
| G2 | storage-root-discovery | ufs-storage + block-discovery + root-filesystem verificados + root_device e root_fstype em fonte primária |
| G3 | modules-firmware | modules-load + firmware-load verificados + módulos builtin-only ou modules-included |
| G4 | console-switch-root | console + switch-root + early_userspace verificados |
| G5 | flash-authorization | **sempre `blocked`** nesta lane |

Cruzamento nos dois sentidos: componente/afirmação verificada sem o
gate correspondente reprova, e gate `pass-offline` sem as afirmações
reprova. Pass em Gi (i≥1) exige G0..G(i-1) pass.

## Score

`offline_percent = round(componentes_verificados/7 × 60 +
gates_G0_G4_pass/5 × 40)`; `hw_percent = 0` sempre. Score fora da
fórmula reprova (número não se infla). Honesto: 0/7 e 1/5 → 8%.

## Checker e fixtures

`lab/swarm/w1-73-initramfs/check_initramfs.py <manifesto.json> [...]`
— fail-closed: chaves exatas em todos os níveis, bool não passa por
int, `"false"` não passa por `false`, enum fora da lista reprova,
`forbidden_actions` é exatamente
`{flash, reboot, ufs-write, gpt-write, dl0-playback}`.
29 fixtures (4 `pass-*`, 25 `fail-*`, uma violação por arquivo) +
`manifest.json` honesto. Testes:
`tests/test_swarm_w1_73_initramfs.py` (fixtures, mutações
fail-closed, CLI, doc).

## O que falta p/ sair do honesto (sem inventar)

1. Fonte primária do root real (PARTUUID/LABEL + fstype) e do caminho
   UFS no 7.3 — DTS/headers vendor antes de qualquer número.
2. Escolha de builder (mkinitcpio é o caminho Arch natural, mas a
   decisão é do Deivison) e geração offline reproduzível do arquivo
   com hash/tamanho/entradas reais.
3. Inventário builtin × módulo do config 7.3 p/ fechar G3 sem chute.
4. Console cedo definido (qual UART/tty) com evidência — sem isso,
   falha de boot é invisível.
5. G5 continua bloqueado: flash só com OK explícito do Deivison,
   fora desta lane.
