# w1-73-gps — GNSS/connsys + NVRAM sagrada (Linux 7.3, rodin/MT6899)

**NAO-FLASHABLE.** Lane offline de julgamento de propostas: nada aqui
abre dispositivo, le particao, liga RF, coleta localizacao, faz flash,
reboot ou escrita em UFS. Sem push a partir desta staging; integracao
e decisao do orquestrador.

## Por que sagrada (e privada)

No MT6899 o GNSS vive no subsistema de conectividade (connsys/STP),
compartilhando calibracao com o modem: `nvram`, `nvdata`, `nvcfg`,
`protect1/2`, `sec1`, `proinfo`, `frp` e `persist` guardam calibracao
de RF e identidade. Escrita/formatacao/restauracao errada pode apagar
calibracao/IMEI de forma irreversivel — nao ha "reflash e volta".
Localizacao e dado pessoal: coordenada, NMEA, efemeride/almanaque e
aiding data nunca entram num manifesto. Ligar o GNSS (`gnss_start`,
`rf_on`), injetar posicao/tempo/assistencia, apagar aiding data ou ler
NMEA mexe no receptor vivo e/ou vaza/forja posicao: proibido aqui.
Nos candidatos (`/dev/stp_gps`, `/dev/gps`, `/dev/gnss`) tem presenca
**nao provada** no rodin/7.3 — `probe_driver` com `state=absent` e
resultado valido e honesto, nao falha da lane.

## O que o checker aceita (allowlist, fail-closed)

Manifesto `w1-73-gps/v1` com `kernel=7.3`, `device=rodin`,
`soc=mt6899`, `flashable/authorizes_flash/authorizes_write/
authorizes_rf=false` (bool exato — `0` nao conta) e operacoes somente:

- `stat`, `read_metadata`, `list_devices` em alvo da allowlist, modo `ro`;
- `hash_readonly` sha256 de particao com **leitura dupla**
  (`read_count>=2`, hashes identicos) — divergencia = FAIL; hash em
  no GNSS e recusado (no nao e particao);
- `probe_driver` (`mtk_gnss`/`connsys`/`stp`/`gps`) com estado provado
  `present`/`absent`; `unknown` nao prova nada, FAIL.

Todo o resto falha: op desconhecida/proibida (`write`, `erase`,
`flash`, `dump`, `ioctl`, `gnss_start`, `inject_location`,
`delete_aiding_data`, `nmea_read`, `bind`...), modo `rw`,
traversal/metacaractere/wildcard no alvo, alvo fora da allowlist
(ex.: `userdata`), chave desconhecida, e qualquer chave de
localizacao/conteudo/identidade (`latitude`, `nmea`, `ephemeris`,
`base64`, `imei`...) em qualquer profundidade — hash pode viajar,
posicao nunca.

## Arquivos

- `lab/swarm/w1-73-gps/matrix.py` — matriz sagrada/allowlist (dados).
- `lab/swarm/w1-73-gps/checker.py` — checker + CLI (0 PASS, 1 FAIL,
  2 entrada ilegivel, tambem fail-closed).
- `lab/swarm/w1-73-gps/fixtures/` — 30 fixtures (3 pass, 27 fail).
- `tests/test_swarm_w1_73_gps.py` — veredito de todas as fixtures,
  CLI e fail-closed de tipos/ausencias.

## Limites

Passar no checker **nao autoriza** executar a proposta no aparelho,
ligar RF nem coletar posicao; so diz que ela e somente-leitura no
papel. Execucao real, qualquer escrita, RF e qualquer flash seguem
exigindo OK explicito do Deivison. LNA/desense seguem nao provados em
hardware (lanes gps 6.6); esta lane nao move placar.
