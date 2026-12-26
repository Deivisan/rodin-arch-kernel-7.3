# w1-73-usb — USB no Linux 7.3: mapa, ordem e gates (NAO-FLASHABLE, HW0)

Lane offline de desenho + checker fail-closed. Não habilita XS-PHY,
ssusb/mtu3, TCPC, gadget ECM/ACM, host/OTG nem VBUS; não prova
enumeração no 7.3. `authorizes=false` em tudo, sempre. Sem push.

## Realidade herdada (não é prova 7.3)

- DTS 7.3: `ssusb/mtu3 + tcpc typec + phy` ausentes (P1); clocks
  pericfg por mapear. MT6375 `chg`/`tcpc` **UNBOUND**.
- Identidade já verificada em lanes anteriores, aqui só travada:
  PHY é **XS-PHY, não TPHY**; MTU3 só pelo fallback `mediatek,mtu3`
  (não inventar `mediatek,mt6899-*`); TCPC MT6375 é **proposta ≠
  merged**; `maximum-speed=high-speed`, **nunca SuperSpeed**;
  VBUS OTG (MT6375) ≠ vusb33 (MT6368) — confundir os dois = FAIL.
- 6.6.166-v2 em HW: USB ECM 0 drops. Herança de ordem apenas;
  `heranca_como_prova_73=false`, sintético nunca como prova.

## Ordem de desenho

1. `phy-xs` — XS-PHY: power/clock/reset/calibração.
2. `ssusb-mtu3` — controller, só após PHY.
3. `tcpc-role` — role Type-C, sem sourcear VBUS.
4. `gadget-ecm` — ECM via configfs/UDC, após controller+role.
5. `gadget-acm` — ACM via configfs/UDC, após controller.
6. `host-otg` — host/OTG + source VBUS, por último.

Teardown na inversa exata. Dono de VBUS: `nenhum-ate-gate`, único;
`vbus_mv=null` até evidência elétrica real — número inventado = FAIL.
Fora de escopo: flash/reboot/UFS/DL0, bind UDC/chg/tcpc, SuperSpeed,
extcon, host OTG real.

## Matriz função × gate (42 celulas, authorizes=false)

Estado: `B` = bloqueado, `P` = pendente. Nenhuma célula aprovada;
matriz incompleta ou célula aprovada = FAIL no checker. Fonte
verificável: `lab/swarm/w1-73-usb/spec.json:matriz_funcao_gate`.

| função \ gate | dts-73-usb | binding-verificado | clocks-resets-supplies | tcpc-proposta-vs-merged | vbus-dono-unico | velocidade-high-speed | ok-explicito-hw |
|---|---|---|---|---|---|---|---|
| phy-xs | B | P | P | P | P | P | B |
| ssusb-mtu3 | B | P | P | P | P | P | B |
| tcpc-role | B | P | B | P | P | P | B |
| gadget-ecm | B | P | P | B | P | P | B |
| gadget-acm | B | P | P | B | P | P | B |
| host-otg | B | P | B | B | B | P | B |

Leitura: DTS 7.3 ausente e OK-HW bloqueiam as seis funções; gadget
depende do TCPC sair de proposta; host/OTG acumula bloqueio de
clocks/supplies, TCPC e dono único de VBUS — é a última função e a
mais bloqueada. PHY e controller são as menos bloqueadas, e mesmo
elas seguem somente-desenho.

## Checker, fixtures e testes

`checker.py` valida: varredura recursiva de `*authorizes`/
`*_authorized != false`; chg/tcpc UNBOUND e DTS ausente herdados;
XS-PHY≠TPHY; fallback `mediatek,mtu3`; TCPC proposta≠merged;
high-speed sem SuperSpeed; VBUS dono único/`nenhum-ate-gate`,
vusb33≠VBUS, `vbus_mv` null; precedências e teardown inverso;
funções somente-desenho inertes; gates pendente/bloqueado na ordem;
matriz 6×7 completa só com B/P; sintético/herança nunca como prova.
`avaliar_funcao` é descritivo: mesmo com os 7 gates descritos,
`authorizes=false`.

20 fixtures (1 PASS + 19 FAIL): authorizes/flash true, bind gadget,
source VBUS ativo, SuperSpeed, TPHY, TCPC merged, compatible MTU3
inventado, vusb33 como VBUS, dono de VBUS antes do gate, `vbus_mv`
inventado, matriz incompleta, célula aprovada, gate aprovado,
gadget antes do controller, teardown fora de ordem, herança como
prova, sintético como prova, DTS alegado presente. Testes em
`tests/test_swarm_w1_73_usb.py` (fixtures, matriz, precedências,
combinações de gates 2^7 por função, doc).

Zero merge/delete/force/flash/reboot/UFS/DL0/VBUS/escrita rodin;
sem push.
