# w1-73-connsys — CONSYS/WMT/STP Wi-Fi/BT/GPS/FM (Linux 7.3, rodin/MT6899)

**NAO-FLASHABLE.** Lane offline de julgamento de propostas: nada aqui
abre dispositivo, liga o CONSYS, carrega firmware, faz flash, reboot
ou escrita em UFS. Sem push a partir desta staging; integracao e
decisao do orquestrador.

## Por que sensivel

CONSYS e o subsistema de conectividade MediaTek: um firmware combo
serve Wi-Fi, Bluetooth, GPS e FM, gerido por WMT e transportado por
STP, com nos de userspace (`/dev/stpwmt`, `/dev/wmtWifi`, `/dev/stpbt`,
`/dev/stpgps`, `/dev/fm`). Ligar/desligar o subsistema, carregar
firmware, comando WMT/STP, `ioctl`, teste de RF e escrita de
calibracao/eFuse mexem no radio vivo; MAC Wi-Fi, BD address BT e
calibracao moram nas particoes sagradas (`nvram`, `nvdata`, `nvcfg`,
`protect1/2`, `sec1`, `proinfo`, `frp`, `persist`) e nao tem
"reflash e volta". Tudo isso e proibido nesta lane.

## O que o checker aceita (allowlist, fail-closed)

Manifesto `w1-73-connsys/v1` com `kernel=7.3`, `device=rodin`,
`soc=mt6899`, `flashable/authorizes_flash/authorizes_write=false`
(bool exato — `0` nao conta) e operacoes somente:

- `stat`, `read_metadata`, `list_devices` em no CONSYS da allowlist,
  modo `ro`;
- `hash_readonly` sha256 com **leitura dupla** (`read_count>=2`, hashes
  identicos) em firmware combo por basename com prefixo/extensao
  conhecidos (`WIFI_RAM_CODE*`, `BT_RAM_CODE*`, `WMT_SOC*`...) ou em
  particao sagrada — divergencia = alvo instavel, FAIL;
- `probe_driver` (`conninfra`/`mtk_connsys`/`wmt`/`stp`/`btmtk`/
  `mtk_wifi`) com estado provado `present`/`absent`; `unknown` nao
  prova nada, FAIL.

Todo o resto falha: op desconhecida/proibida (`power_on/off`,
`firmware_load`, `wmt_command`, `stp_send`, `rf_test`, `set_mac`,
`set_bd_address`, `efuse_write`, `write`, `flash`, `dump`, `ioctl`...),
hash em no CONSYS, modo `rw`, traversal/metacaractere/wildcard,
firmware com diretorio ou sem prefixo conhecido, alvo fora da
allowlist (ex.: `userdata`), chave desconhecida, e qualquer chave de
conteudo/identidade (`content`, `base64`, `mac_address`,
`bd_address`, `wifi_password`, `calibration`, `efuse`...) em qualquer
profundidade — hash pode viajar, dado nunca.

## Arquivos

- `lab/swarm/w1-73-connsys/matrix.py` — matriz nos/sagradas/allowlist.
- `lab/swarm/w1-73-connsys/checker.py` — checker + CLI (0 PASS, 1 FAIL,
  2 entrada ilegivel, tambem fail-closed).
- `lab/swarm/w1-73-connsys/fixtures/` — 30 fixtures (3 pass, 27 fail).
- `tests/test_swarm_w1_73_connsys.py` — veredito de todas as fixtures,
  CLI e fail-closed de tipos/ausencias/profundidade.

## Limites

Passar no checker **nao autoriza** executar a proposta no aparelho;
so diz que ela e somente-leitura no papel. Execucao real, qualquer
escrita, ligar o CONSYS e qualquer flash seguem exigindo OK explicito
do Deivison.
