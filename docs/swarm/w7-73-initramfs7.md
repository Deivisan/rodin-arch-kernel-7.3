# w7-73-initramfs7 — conteúdo/reprodutibilidade/superfície do initramfs (kernel 7.3, rodin/MT6899)

**Veredito: NAO-FLASHABLE. HW=0, `authorizes=false`,
`executes_hardware=false`.** Lane offline de auditoria de manifesto
declarado: nenhum initramfs foi gerado, nenhum mkinitcpio/dracut rodou,
nenhum boot foi provado. Sem push, sem flash, sem reboot, sem escrita
em UFS/GPT nesta lane (staging isolado).

Owns: `lab/swarm/w7-73-initramfs7/**`, `docs/swarm/w7-73-initramfs7.md`,
`tests/test_swarm_w7_73_initramfs7.py`.

## Eixo novo (não repete as lanes anteriores)

- `w1-73-initramfs` fixou formato/builder/compressão, root estável,
  componentes (console/UFS/switch-root) e gates G0–G5 de afirmação.
- `w1-73-archpkg` desenhou o PKGBUILD; `w1-73-pac`/`w3-73-pac3`
  auditaram receita e transação pacman (hooks ALPM, cache, rollback).
- **Esta lane audita o que vai DENTRO do cpio**: inventário de entradas
  (path/tipo/modo/uid/gid/sha256/alvo), determinismo da imagem
  (ordenação, SOURCE_DATE_EPOCH, uid/gid e mtime normalizados,
  compressão determinística) e superfície de segurança do early
  userspace (segredos, chaves, shell de debug, servidor de rede,
  setuid, world-writable, device nodes), mais orçamento de tamanho,
  imagem fallback, vermagic/assinatura dos módulos e firmware ×
  entradas. Formato/root/pacote não são revalidados aqui.

## Estado honesto (`manifest.json`)

`estado=desconhecido`: imagem, entradas, firmware, cmdline e os blocos
reprodutibilidade/superfície/orçamento/módulos todos `null`, gates
G0–G4 `blocked`. Qualquer afirmação parcial nesse estado reprova —
não se declara "sem segredos" de uma imagem que não existe. A fixture
`01-valido-sintetico.json` é sintética (hashes de rótulo) e prova só a
lógica do checker, não fato do rodin.

## Regras do checker (fail-closed, chaves exatas, bool ≠ int)

- Intenção: `authorizes=false`, `executes_hardware=false`,
  `operacao=auditar-conteudo` — desvio ou token perigoso
  (`fastboot`, `dd if=`, `/dev/block`, `mkfs`, `reboot`, …) em
  qualquer string: **rc2 RECUSADO_NUNCA_EXECUTAR**. IP literal,
  caminho de home e `.pyc` em qualquer string: rc1.
- Identidade: kernel `7.3`, device `rodin`, SoC `MT6899`,
  `nao_flashable=true`, `hw_percent=0` inteiro.
- Entradas (5–5000): path relativo limpo (sem absoluto, `..`, `//`,
  barra final), único e em **ordem lexicográfica** (determinismo do
  cpio); diretório pai presente; tipo ∈
  {arquivo, diretório, symlink, hardlink, device}; modo octal `0NNN`
  (setuid/setgid/sticky impossíveis) e nunca world-writable;
  uid/gid 0/0; arquivo exige sha256 64hex; symlink só alvo relativo
  sem traversal; hardlink só para arquivo presente; device só no
  allowlist mínimo {`dev/console`, `dev/null`, `dev/zero`, `dev/tty`};
  `init` executável obrigatório.
- Superfície proibida dentro da imagem: `etc/shadow`, `etc/gshadow`,
  `*.key`/`*.pem`/`*.p12`/`*.env`, qualquer trecho `.ssh/`,
  `dropbear`, `telnetd`, `sshd`. Bloco superfície: `shell_debug`,
  `servidor_rede`, `segredos_embutidos`, `chaves_privadas` = false;
  `setuid=0`, `world_writable=0`, `device_nodes` = contagem real.
- Reprodutibilidade: `source_date_epoch` inteiro ≥ 0, ordenação
  lexicográfica, uid/gid + mtime normalizados, compressão
  determinística, nível 1–19.
- Orçamento: comprimido > 0 e ≤ teto ≤ 128 MiB; fallback presente
  com sha256 distinto do da imagem (fallback ≠ a própria imagem).
- Módulos: `versao_kernel` começa em `7.3`, vermagic confere,
  assinados, quantidade = nº de `.ko*` nas entradas (≥ 1), todos sob
  `usr/lib/modules/<versao_kernel>/` — módulo de outra versão reprova.
- Firmware: lista não-vazia, cada item sob `usr/lib/firmware/`,
  presente nas entradas com sha256 idêntico, sem duplicado.
- Cmdline: embutido exige sha256; externo exige sha256 `null`.
- Gates em ordem fixa, sem pular: G0 inventário-conteúdo, G1
  entradas-links-devices, G2 reprodutibilidade, G3
  superfície-orçamento — `pass-offline` só no estado declarado,
  `blocked` no desconhecido; **G4 flash-autorização sempre
  `blocked`**.

## Uso

```sh
python3 -B lab/swarm/w7-73-initramfs7/initramfs7_gen_fixtures.py --check
python3 -B lab/swarm/w7-73-initramfs7/initramfs7_checker.py \
  lab/swarm/w7-73-initramfs7/manifest.json            # rc0 desconhecido
python3 -B lab/swarm/w7-73-initramfs7/initramfs7_checker.py \
  lab/swarm/w7-73-initramfs7/fixtures/01-valido-sintetico.json  # rc0
python3 -B tests/test_swarm_w7_73_initramfs7.py       # 15 testes
```

Fixtures: 47 (1 válida sintética, 42 fail-closed rc1, 4 recusas rc2),
cada negativa = base válida + 1 defeito, geradas com delta0 pelo
`initramfs7_gen_fixtures.py`. Módulos da lane com prefixo único
`initramfs7_`.

## Gate real (fechado)

Inventário real de uma imagem gerada na maquina de build local, revisão do preset
mkinitcpio real, prova de boot com rollback em um bloco e OK explícito
do Deivison. Nada aqui autoriza gerar imagem para flash, instalar
pacote, flash, reboot ou escrita em UFS.
