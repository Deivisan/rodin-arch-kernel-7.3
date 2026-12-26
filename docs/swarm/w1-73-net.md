# w1-73-net — rede CCMNI/WLAN/RNDIS (Linux 7.3, rodin/MT6899)

**NAO-FLASHABLE.** Lane offline de julgamento de propostas: nada aqui
abre socket/dispositivo, sobe interface, faz flash, reboot ou escrita
em UFS. Sem push a partir desta staging; integracao e decisao do
orquestrador.

## Escopo e risco

Tres caminhos de dados: **CCMNI** (`ccmni0..3`, dados do modem via
CCCI — nao confundir com os nos de controle da lane w1-73-modem),
**WLAN** (`wlan0`/`p2p0`/`ap0`, subsistema CONSYS/CONNINFRA) e
**tethering USB** (`rndis0`/`usb0`, gadget RNDIS/NCM), mais `lo`.
Mudar estado (link up/down, endereco, rota, firewall, rfkill, MTU,
MAC, firmware de conectividade, modulo) pode derrubar radio/rede e
mascarar o estado real que a bring-up 7.3 precisa medir; capturar
pacote expoe conteudo. Tudo isso e proibido nesta lane.

## O que o checker aceita (allowlist, fail-closed)

Manifesto `w1-73-net/v1` com `kernel=7.3`, `device=rodin`,
`soc=mt6899`, `flashable/authorizes_flash/authorizes_write/
authorizes_network_change=false` (bool exato — `0` nao conta) e
operacoes somente:

- `stat`, `read_metadata`, `list_interfaces` em interface da
  allowlist, sysfs dela (`mtu`/`operstate`/`statistics`) ou
  `/proc/net/dev|route`, modo `ro`; MTU declarado em [576, 9000];
- `read_counters` com contadores agregados da allowlist
  (`rx/tx_bytes|packets|errors|dropped`), inteiros >= 0;
- `link_state` provado `up`/`down` e `probe_driver`
  (`ccmni`/`conninfra`/`wlan`/`cfg80211`/`rndis`...) com estado
  provado `present`/`absent`; `unknown` nao prova nada, FAIL.

Todo o resto falha: op de mudanca/captura (`link_up`, `iptables`,
`rfkill_unblock`, `set_mac`, `tcpdump`, `firmware_load`,
`modprobe`...), modo `rw`, interface fora da allowlist (ex.: `eth0`),
wildcard/traversal/metacaractere, folha sysfs de identidade
(`.../address`), operacao duplicada, chave desconhecida e qualquer
chave de identidade/conteudo (`mac_address`, `ssid`, `psk`,
`ip_address`, `payload`, `pcap`...) em qualquer profundidade —
contador pode viajar, pacote/MAC/SSID nunca.

## Arquivos

- `lab/swarm/w1-73-net/matrix.py` — allowlists/proibidas (dados).
- `lab/swarm/w1-73-net/checker.py` — checker + CLI (0 PASS, 1 FAIL,
  2 entrada ilegivel, tambem fail-closed).
- `lab/swarm/w1-73-net/fixtures/` — 30 fixtures (4 pass, 26 fail).
- `tests/test_swarm_w1_73_net.py` — veredito de todas as fixtures,
  CLI e fail-closed de tipos/ausencias.

## Limites

Passar no checker **nao autoriza** executar a proposta no aparelho;
so diz que ela e somente-leitura no papel. Presenca real de
driver/interface no 7.3 nao e afirmada aqui (fixtures sinteticas).
Execucao real, qualquer mudanca de rede e qualquer flash seguem
exigindo OK explicito do Deivison.
