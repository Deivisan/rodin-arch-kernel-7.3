# w1-73-ufs — UFS / ufshcd-mtk (Linux 7.3, rodin/MT6899)

**NAO-FLASHABLE.** Lane offline de julgamento de propostas: nada aqui
abre dispositivo, le particao/LUN, faz query UFS, flash, reboot ou
**escrita em UFS** (zero writes, sempre). Sem push a partir desta
staging; integracao e decisao do orquestrador.

## Por que sagrado

O UFS do rodin guarda tudo: LUNs de boot (`boot0`/`boot1`, preloader/lk),
LUN RPMB (chave de autenticacao, contador anti-rollback, `frp` — escrita
errada e irreversivel), GPT e a cadeia de boot verificado (`vbmeta`,
`boot`, `init_boot`, `vendor_boot`, `dtbo`, `tee`). Query UFS nao e
inocente: o mesmo canal (`UFS_IOCTL_QUERY`, `/dev/ufs-bsg*`, `sg_raw`)
que le um descritor escreve atributo/flag (`bBootLunEn`,
`bConfigDescrLock`), provisiona LU e formata unidade. `blkdiscard`,
`fstrim`, write-booster flush, hibern8 e mudanca de gear/power tambem
mexem no estado do dispositivo. Tudo isso e proibido nesta lane, mesmo
com rotulo de "leitura".

## O que o checker aceita (allowlist, fail-closed)

Manifesto `w1-73-ufs/v1` com `kernel=7.3`, `device=rodin`,
`soc=mt6899`, `flashable/authorizes_flash/authorizes_write=false`
(bool exato — `0` nao conta) e operacoes somente:

- `stat`, `read_metadata` em particao da allowlist ou sysfs do host,
  modo `ro`; LUN cru (`sda`..`sdd`), `/dev/ufs-bsg*` e RPMB: **so
  `stat`**, nunca leitura/hash/query;
- `hash_readonly` sha256 com **leitura dupla** (`read_count>=2`, hashes
  identicos) — divergencia = FAIL; `userdata` fora da allowlist (dado
  do usuario nao entra em manifesto);
- `probe_driver` (`ufshcd-mediatek`/`phy-mtk-ufs`/...) com estado
  provado `present`/`absent`; `unknown` nao prova nada, FAIL;
- `read_descriptor` (`device`/`geometry`/`unit`/`health`/`power`/
  `string`/`interconnect`; `configuration` e o descritor que se
  escreve no provisionamento — FAIL) e `read_attribute` da allowlist;
- sanidade declarada: link `gear` HS-G1..G5 + `lanes` 1-2 + `rate` A/B
  sempre juntos; geometria fecha (`capacity_bytes =
  sector_size*block_count`, setor 512/4096); health nas faixas JEDEC
  (`pre_eol_info` 0-3, `life_time_est_*` 0-11).

Todo o resto falha: op desconhecida/proibida (`write`, `erase`,
`format`, `flash`, `ioctl`, `rpmb_write`, `set_attribute`, `provision`,
`blkdiscard`, `write_booster_flush`, `hibern8_enter`...), modo `rw`,
traversal/metacaractere/wildcard no alvo, alvo fora da allowlist,
chave desconhecida, e qualquer chave de conteudo/chave (`content`,
`base64`, `rpmb_key`, `auth_key`, `serial`...) em qualquer
profundidade — hash pode viajar, dado e chave nunca.

## Arquivos

- `lab/swarm/w1-73-ufs/matrix.py` — matriz sagrada/allowlist (dados).
- `lab/swarm/w1-73-ufs/checker.py` — checker + CLI (0 PASS, 1 FAIL,
  2 entrada ilegivel, tambem fail-closed).
- `lab/swarm/w1-73-ufs/fixtures/` — 28 fixtures (4 pass, 24 fail).
- `tests/test_swarm_w1_73_ufs.py` — veredito de todas as fixtures,
  CLI e fail-closed de tipos/ausencias.

## Limites

Passar no checker **nao autoriza** executar a proposta no aparelho;
so diz que ela e somente-leitura no papel. Execucao real, qualquer
escrita em UFS e qualquer flash seguem exigindo OK explicito do
Deivison. Faixas de gear/health sao sanidade generica UFS, nao
afirmacao de especificacao do rodin (fixtures sao sinteticas).
