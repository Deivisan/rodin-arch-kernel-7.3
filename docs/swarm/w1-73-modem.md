# w1-73-modem — CCCI/CCIF + NVRAM sagrada (Linux 7.3, rodin/MT6899)

**NAO-FLASHABLE.** Lane offline de julgamento de propostas: nada aqui
abre dispositivo, le particao, faz flash, reboot ou escrita em UFS.
Sem push a partir desta staging; integracao e decisao do orquestrador.

## Por que sagrada

`nvram`, `nvdata`, `nvcfg`, `protect1/2`, `sec1`, `proinfo`, `frp` e
`persist` guardam calibracao de RF e identidade do modem. Escrita,
formatacao ou restauracao errada pode apagar IMEI/calibracao de forma
irreversivel — nao ha "reflash e volta". CCCI expoe nos a userspace
(`/dev/ccci_fs`, `/dev/ccci_md1_sta`, `/dev/ttyC0`...); CCIF e o
transporte interno kernel<->MD, sem no proprio. `ioctl`, comando AT,
dump de conteudo e `open_rw` nesses nos sao equivalentes a mexer no
modem vivo: proibidos nesta lane.

## O que o checker aceita (allowlist, fail-closed)

Manifesto `w1-73-modem/v1` com `kernel=7.3`, `device=rodin`,
`soc=mt6899`, `flashable/authorizes_flash/authorizes_write=false`
(bool exato — `0` nao conta) e operacoes somente:

- `stat`, `read_metadata`, `list_devices` em alvo da allowlist, modo `ro`;
- `hash_readonly` sha256 com **leitura dupla** (`read_count>=2`, hashes
  identicos) — divergencia = particao instavel ou leitura suja, FAIL;
- `probe_driver` (`ccci`/`ccif`/`mtk_ccci`/`mtk_ccif`) com estado
  provado `present`/`absent`; `unknown` nao prova nada, FAIL.

Todo o resto falha: op desconhecida/proibida (`write`, `erase`,
`format`, `flash`, `dump`, `ioctl`, `at_command`...), modo `rw`,
traversal/metacaractere/wildcard no alvo, alvo fora da allowlist
(ex.: `userdata`), chave desconhecida, e qualquer chave de
conteudo/identidade (`content`, `base64`, `imei`, `serial`...) em
qualquer profundidade — hash pode viajar, dado nunca.

## Arquivos

- `lab/swarm/w1-73-modem/matrix.py` — matriz sagrada/allowlist (dados).
- `lab/swarm/w1-73-modem/checker.py` — checker + CLI (0 PASS, 1 FAIL,
  2 entrada ilegivel, tambem fail-closed).
- `lab/swarm/w1-73-modem/fixtures/` — 24 fixtures (3 pass, 21 fail).
- `tests/test_swarm_w1_73_modem.py` — veredito de todas as fixtures,
  CLI e fail-closed de tipos/ausencias.

## Limites

Passar no checker **nao autoriza** executar a proposta no aparelho;
so diz que ela e somente-leitura no papel. Execucao real, qualquer
escrita e qualquer flash seguem exigindo OK explicito do Deivison.
