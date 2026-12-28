# w14-73-dmverity14 — dm-verity / fs-verity (desenho)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Kernel 7.3 rodin · **NAO-FLASHABLE** · HW=0 · `authorizes=false` ·
sem flash/push. Placar de referência: 54/190 (main `b8fd726`); esta lane
não move placar — é desenho offline, sem prova de hardware.

## Escopo

Comparar e desenhar as duas camadas de integridade, sem alegar artefato
nenhum:

- **dm-verity**: hashtree por bloco sobre partição read-only; âncora =
  root hash (vbmeta/AVB ou cmdline assinada); FEC Reed-Solomon opcional;
  modos de erro `eio|restart|panic|ignore_corruption`.
- **fs-verity**: Merkle tree por arquivo (ext4/f2fs/btrfs); âncora =
  file digest ou assinatura builtin verificada contra keyring.

Código: `lab/swarm/w14-73-dmverity14/dmverity14_matrix.py`
(`MATRIX` 12 linhas, `validate()` fail-closed, `FIXTURES` 20 casos
espelhados em `fixtures/*.json`).

## Invariantes (fail-closed)

- `hash`/`root_hash`/`salt`/`merkle_root`/`file_digest`/`signature`/
  `keyring`/`vbmeta_digest` sempre **null** — hash não se inventa; só
  entra quando houver imagem/arquivo real gerado e medido fora da lane.
- Nenhum device alegado: `target_device`, `partition`, `data_device`,
  `hashtree_device` sempre **null** (nenhum caminho `/dev/...` afirmado).
- `status=NAO-FLASHABLE`, `flashable=false`, `hw_proven=0`,
  `authorizes=false` — o veredito do validador nunca autoriza
  flash/boot/escrita em UFS.
- Algoritmo de desenho: `sha256` (alt. `sha512`); blocos dm
  data/hash ∈ potências suportadas (desenho 4096/4096); fs-verity
  `block_size=4096` (page size assumido, não medido no rodin).
- FEC ligado exige `fec_roots` inteiro 2..16; desligado exige null.
- Subsistema desligado exige campos de desenho null (canônico);
  desenho com dm e fs desligados é rejeitado (vazio).
- Chaves extras/ausentes, tipos errados (bool≠int) → rejeitado.

## Pendências reais (fora da lane, sem alegação)

1. Confirmar suporte/config no defconfig 7.3 (`CONFIG_DM_VERITY`,
   `CONFIG_FS_VERITY` + fs alvo) — não verificado aqui.
2. Definir âncora de confiança real (AVB/vbmeta vs. digest em keyring)
   e quem assina — decisão do Deivison.
3. Gerar hashtree/digest de imagem real e medir em hardware — HW segue 0
   até lá; nada disso autoriza flash por si só.

## Testes

`tests/test_swarm_w14_73_dmverity14.py` — só esta lane, sem pyc
(`PYTHONDONTWRITEBYTECODE=1`).
