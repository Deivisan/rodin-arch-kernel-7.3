# w9-73-typecpd9 — USB-C PD no Linux 7.3: contratos PDO/PPS, roles DRP, alt-mode DP (NAO-FLASHABLE, HW=0)

Lane offline de desenho + checker fail-closed, eixo NOVO frente as
lanes usb (w1 mapa funcao×gate, w3 maquina DRD, w4 bring-up, w5
descritores, w6 EP0/CDC): aqui o **Power Delivery** — PDOs sink/source
(fixed/battery/variable/augmented-PPS), RDO/contrato, swaps PR/DR/VCONN,
Rp/Rd/CC e alt-mode DisplayPort. Nao habilita TCPC, nao sourceia VBUS,
nao negocia PD, nao entra em alt-mode. **Negociacao nunca alegada**:
sem medicao de bancada/captura CC, todo valor e null honesto.
`authorizes=false` em tudo, sempre. Sem push.

## Realidade herdada (nao e prova 7.3)

- DTS 7.3: `ssusb/mtu3 + tcpc typec + phy` ausentes; MT6375
  `chg`/`tcpc` **UNBOUND**; TCPC proposta ≠ merged; PHY **XS-PHY, nao
  TPHY**; MTU3 so fallback `mediatek,mtu3`; `maximum-speed=high-speed`,
  nunca SuperSpeed; `vbus_mv=null`.
- 6.6.166-v2 em HW: USB ECM 0 drops — heranca de funcao apenas; log PD
  ou captura CC do 6.6 nao prova contrato no 7.3
  (`heranca_como_prova_73=false`, sintetico nunca como prova).

## PD: desenho travado, nada negociado

- Sink PDOs desenhados por categoria (fixed, augmented-PPS, battery,
  variable) e source PDOs (fixed, augmented-PPS), todos com
  tensao/corrente/potencia **null**, `ofertado=false`, `aceito=false`:
  numero de PDO sem datasheet/medicao do rodin = FAIL (nem o classico
  5 V/3 A entra como alegacao desta placa).
- PPS: `suportado=null`, tensao/corrente solicitadas null, keep-alive
  nao executado. EPR: nao alegado, valores null, Enter-EPR nao
  executado. `contrato_ativo`/`rdo`/`pdo_selecionado` null;
  explicit/implicit contract nao alegados.
- Mensagens PD desenhadas (source/sink-capabilities, request, accept,
  ps-rdy, reject, wait, soft/hard-reset, vdm): nenhuma enviada,
  recebida ou executada.

## Roles DRP e alt-mode

- Desenho de roles {source, sink, drp}; `power_role_atual`,
  `data_role_atual`, `vconn_owner`, try-src/try-snk, Rp, Rd e
  orientacao CC1/CC2 todos **null**; PR/DR/VCONN swap nao executados.
- Alt-mode DP: `suportado=null` (null honesto — nem sim nem nao sem
  prova), SVID/pin-assignment/HPD/lanes null, nao entered.
  Thunderbolt idem. VDM/discover-identity nao executados.

## Matriz item × gate (54 celulas, authorizes=false)

`B` = bloqueado, `P` = pendente. Nenhuma celula aprovada; matriz
incompleta ou celula aprovada = FAIL. Fonte:
`lab/swarm/w9-73-typecpd9/spec.json:matriz_item_gate`.

| item \ gate | tcpc-binding | dts-typec-pd | pdo-medicao-bancada | contrato-prova-hw | altmode-dp-prova | ok-explicito-hw |
|---|---|---|---|---|---|---|
| sink-pdo-fixed | B | B | P | B | B | B |
| sink-pdo-pps | B | B | B | B | B | B |
| source-pdo | B | B | B | B | B | B |
| contrato-rdo | B | B | B | B | B | B |
| pr-swap | B | B | B | B | B | B |
| dr-swap | B | B | P | B | B | B |
| vconn-swap | B | B | B | B | B | B |
| altmode-dp | B | B | P | B | B | B |
| epr | B | B | B | B | B | B |

Leitura: binding do TCPC, DTS typec/PD, prova de contrato, prova de
alt-mode e OK-HW bloqueiam os 9 itens; so a medicao de PDO em bancada
esta pendente (e ela sozinha nao destrava nada).

## Checker, fixtures e testes

`typecpd9_checker.py` valida: chaves de topo exatas; varredura
recursiva de `*authorizes`/`*_authorized != false` (inclusive string);
herdado canonico (UNBOUND, XS-PHY, high-speed, vbus null); negociacao/
contrato/RDO nunca alegados; categorias PDO canonicas com valores
null e nao ofertados/aceitos; PPS/EPR null; mensagens nao
enviadas/executadas; roles atuais/Rp/Rd/CC null e swaps nao
executados; alt-mode DP/Thunderbolt null honesto; gates na ordem
bloqueado/pendente; matriz 9×6 so B/P; sintetico/log-6.6/captura-CC
nunca como prova; sha256 null. `typecpd9_avaliar` e descritivo: mesmo
com os 6 gates descritos, `authorizes=false`.

37 fixtures (1 PASS + 36 FAIL): authorizes/flash/string, chave extra,
hw_proof, negociacao/contrato/RDO alegados, tensao/corrente/PPS
inventados, PPS suportado/solicitado, source ofertado, EPR, mensagem
enviada, ps-rdy executado, roles/CC/Rp alegados, swaps, DP
suportado/pin/entered, VDM, gate/matriz aprovados, matriz incompleta,
TCPC merged/bound, SuperSpeed, vbus inventado, log-6.6 como prova,
sha inventado, spec vazio. Testes em
`tests/test_swarm_w9_73_typecpd9.py`.

Zero merge/delete/force/flash/reboot/UFS/DL0/bind/VBUS/swap/VDM/
escrita rodin; sem push.
