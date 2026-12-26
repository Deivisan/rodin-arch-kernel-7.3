# w11-73-extcon11 — extcon no Linux 7.3: estados desenho null (NAO-FLASHABLE, HW=0)

Lane offline de desenho + checker fail-closed, eixo NOVO frente a
`w9-73-typecpd9` (PD: PDO/PPS, roles DRP, alt-mode DP): aqui o
**framework extcon** — estados/cabos, provider, transições, detecção
ID/VBUS/BC1.2, notifier/uevent/sysfs e consumidores. Não registra
provider, não faz bind, não notifica, não emite uevent.
**Estado nunca alegado**: sem provider bound e sem prova HW, todo estado atual é null
honesto — nem conectado nem desconectado. `authorizes=false` em tudo,
sempre. Sem push.

## Realidade herdada (não é prova 7.3)

- DTS 7.3: `ssusb/mtu3 + tcpc typec + phy` ausentes; MT6375
  `chg`/`tcpc` **UNBOUND**; TCPC proposta ≠ merged; PHY **XS-PHY, não
  TPHY**; MTU3 só fallback `mediatek,mtu3`; `maximum-speed=high-speed`,
  nunca SuperSpeed; `vbus_mv=null`.
- 6.6.166-v2 em HW: USB ECM 0 drops — herança de função apenas; log,
  dmesg ou sysfs do 6.6 não provam estado extcon no 7.3
  (`heranca_como_prova_73=false`, sintético nunca como prova).

## Estados: desenho travado, nada alegado

- 8 estados desenhados: `usb`, `usb-host`, `chg-usb-sdp`,
  `chg-usb-cdp`, `chg-usb-dcp`, `chg-usb-aca`, `jack-headphone`,
  `jack-microphone`. Em todos: `estado_atual`/`attached`/`valor_raw`/
  `consumidor` **null**, `notificado=false`. `attached=false` também
  falha no checker: null honesto, sem prova não se alega nem ausência.
- Provider: `suportado=null` (null honesto), nome/provider atual/
  of_node/dev_name/cable_count null, `registrado=false`, `bound=false`.
  Nomear provider (ex.: MT6375) como extcon do rodin sem DTS/binding
  provado = FAIL.
- 7 transições desenhadas (detached↔usb, detached↔usb-host,
  sdp→cdp, cdp→dcp, jack-in→jack-out): nenhuma executada,
  timestamp/seq null.
- Detecção: ID pin, VBUS detect, tipo BC1.2, debounce, limiar, IRQ,
  GPIO e canal ADC todos **null**; poll/IRQ não executados. Número de
  debounce/limiar sem datasheet/medição = FAIL.
- Notifier: não registrado, eventos emitidos null, uevent não emitido,
  `sysfs_state`/`sysfs_name` null. Consumidores desenhados
  (usb-gadget, usb-host, charger, audio-jack): desligados, estado
  recebido null.

## Matriz item × gate (54 células, authorizes=false)

`B` = bloqueado, `P` = pendente. Nenhuma célula aprovada; matriz
incompleta ou célula aprovada = FAIL. Fonte:
`lab/swarm/w11-73-extcon11/spec.json:matriz_item_gate`.

| item \ gate | provider-binding | dts-extcon | estado-prova-hw | consumidor-prova | debounce-medicao | ok-explicito-hw |
|---|---|---|---|---|---|---|
| provider | B | B | B | B | P | B |
| estado-usb | B | B | B | B | P | B |
| estado-usb-host | B | B | B | B | P | B |
| estado-chg-sdp-cdp-dcp | B | B | B | B | B | B |
| estado-aca | B | B | B | B | B | B |
| estado-jack | B | B | B | B | P | B |
| notifier-uevent | B | B | B | B | B | B |
| consumidores | B | B | B | B | B | B |
| sysfs-state | B | B | B | B | B | B |

Leitura: binding do provider, DTS extcon, prova de estado, prova de
consumidor e OK-HW bloqueiam os 9 itens; só a medição de debounce está
pendente (e ela sozinha não destrava nada).

## Checker, fixtures e testes

`extcon11_checker.py` valida: chaves de topo exatas; varredura
recursiva de `*authorizes`/`*_authorized != false` (inclusive string);
`hw_proof` int exato 0 (bool-int falha); herdado canônico (UNBOUND,
XS-PHY, high-speed, vbus null); provider null honesto e não
registrado/bound; 8 estados canônicos com atual/attached/raw null e não
notificados; transições não executadas; detecção null; notifier/uevent
não emitidos e sysfs null; consumidores desligados; gates na ordem
bloqueado/pendente; matriz 9×6 só B/P; sintético/log-6.6/dmesg/sysfs
nunca como prova; sha256 null. `extcon11_avaliar` é descritivo: mesmo
com os 6 gates descritos, `authorizes=false`.

Fixtures em `lab/swarm/w11-73-extcon11/fixtures/` (1 PASS + FAILs):
authorizes/flash/string, chave extra, hw_proof bool/1, estado
attached/atual/raw alegados, attached=false, provider
suportado/nome/bound, transição executada/timestamp, debounce/BC1.2/
IRQ inventados, uevent/sysfs alegados, consumidor ligado, gate/matriz
aprovados, matriz incompleta, TCPC bound/merged, SuperSpeed, vbus
inventado, log-6.6/sysfs como prova, sha inventado, spec vazio.
Testes em `tests/test_swarm_w11_73_extcon11.py`.

Zero merge/delete/force/flash/reboot/UFS/DL0/bind/notifier/uevent/
escrita rodin; sem push.
