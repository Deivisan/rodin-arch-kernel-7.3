# w9-73-erofs9 — rootfs read-only EROFS + overlay tmpfs + verity (kernel 7.3, rodin/MT6899)

**Veredito: NAO-FLASHABLE. HW=0, `authorizes=false`,
`executes_hardware=false`.** Lane offline de contrato declarado:
nenhuma imagem EROFS foi gerada, nada foi montado, nenhum verity foi
habilitado, zero escrita em UFS. Sem push/flash/reboot nesta staging;
integração é decisão do orquestrador.

Owns: `lab/swarm/w9-73-erofs9/**`, `docs/swarm/w9-73-erofs9.md`,
`tests/test_swarm_w9_73_erofs9.py`. Módulos `erofs9_`.

## Eixo novo (não repete lanes anteriores)

Lido antes: `docs/swarm/*erofs*`/`*f2fs*` (inexistentes) e `*fs*`
(`w1-73-ufs`, `w1/w7-73-initramfs*`). UFS tratou de operações
somente-leitura no dispositivo; initramfs, do conteúdo do cpio.
**Esta lane define o contrato do rootfs Arch imutável**: imagem EROFS
montada `ro` como lower, escrita só em overlay tmpfs volátil, e
integridade fs-verity/dm-verity como pré-condição — de modo que o
sistema rodando não tenha caminho de escrita para o UFS.

## Contrato (fail-closed, chaves exatas, bool ≠ int)

- Identidade: schema `w9-73-erofs9/v1`, kernel `7.3`, device `rodin`,
  SoC `MT6899`, `nao_flashable=true`, `hw_percent=0` inteiro,
  `authorizes`/`executes_hardware=false` exatos (`0` reprova).
- Estado honesto: `manifest.json` é `estado=desconhecido` com os 4
  blocos `null` e gates `blocked` — nenhuma imagem EROFS do rodin
  existe/medida; afirmar bloco nesse estado reprova. Fixtures
  `pass_*_sintetico` provam só a lógica (hashes de rótulo).
- Rootfs: `tipo=erofs`, `modo=ro`, compressão ∈
  {lz4, lz4hc, lzma, zstd, nenhuma}, `tamanho_bytes>0`, `sha256`
  64hex, somente-leitura nativo `true`, `journal=false` (EROFS não
  tem), `reparo_com_escrita=false`.
- Overlay: `overlayfs`, lower `erofs-ro`, **upper/work `tmpfs`**
  (upper em f2fs/ext4/UFS reprova), `persistente=false`, tmpfs em
  (0, 4 GiB], `dirs_writable` ⊆ {/etc, /var, /home, /root} contendo
  /etc e /var — `/usr` e `/boot` writable reprovam sempre.
  Consequência assumida: config/pacotes não persistem entre boots.
- Integridade: fs-verity e/ou dm-verity (nenhum reprova),
  `hash_algo` sha256/sha512 com `root_hash` de 64/128hex casando o
  algoritmo, `assinatura_exigida=true`, `modo_verificacao=enforcing`
  (`logging` reprova), `em_falha` ∈ {io-error, restart, panic}
  (permitir e seguir reprova).
- Zero escrita UFS: `writes=0` inteiro e `trim`, `discard`,
  `journal_em_ufs`, `swap_em_ufs`, `overlay_em_ufs`,
  `pacman_direto_no_rootfs` todos `false` exatos; atualização só
  `nova-imagem-fora-de-escopo` (pacman no rootfs imutável não existe;
  imagem nova é outra lane, com OK do Deivison).
- Gates em ordem fixa: G0 rootfs-erofs-ro, G1 overlay-tmpfs,
  G2 integridade-verity, G3 zero-escrita-ufs — `pass-offline` só no
  estado declarado, `blocked` no desconhecido; **G4
  flash-autorização sempre `blocked`**.
- Recusa rc2: token perigoso em qualquer string (fastboot, mkfs,
  dd if=, /dev/block, remount,rw, blkdiscard, fstrim,
  veritysetup format, dmsetup create, reboot) ou entrada ilegível.
  Chave de segredo/conteúdo, IP literal, caminho de home e `.pyc`:
  rc1.

## Arquivos

- `lab/swarm/w9-73-erofs9/erofs9_checker.py` — checker + CLI
  (0 PASS, 1 FAIL, 2 recusado/ilegível).
- `lab/swarm/w9-73-erofs9/erofs9_gen_fixtures.py` — gera/confere
  33 fixtures (4 pass, 29 fail) + `manifest.json` honesto.
- `lab/swarm/w9-73-erofs9/matriz.json` — contrato resumido.
- `tests/test_swarm_w9_73_erofs9.py` — 18 testes.

## Uso

```sh
python3 -B lab/swarm/w9-73-erofs9/erofs9_gen_fixtures.py --check
python3 -B lab/swarm/w9-73-erofs9/erofs9_checker.py \
  lab/swarm/w9-73-erofs9/manifest.json \
  lab/swarm/w9-73-erofs9/fixtures/pass_*.json
python3 -B -m unittest tests.test_swarm_w9_73_erofs9 -v
```

## Limites

Passar no checker não prova que o kernel 7.3 do rodin tem
`CONFIG_EROFS_FS`/`CONFIG_FS_VERITY`/`CONFIG_DM_VERITY`, nem que
overlay sobre EROFS+tmpfs sobe no aparelho — isso é medição futura
em build/HW autorizado. Teto de tmpfs e dirs writable são política
desta lane, não especificação do rodin.
