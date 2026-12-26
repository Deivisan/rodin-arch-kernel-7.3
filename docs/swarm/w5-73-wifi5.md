# w5-73-wifi5 — datapath/QoS/offload Wi-Fi no 7.3 (rodin/MT6899)

Owns: `lab/swarm/w5-73-wifi5/**`, `docs/swarm/w5-73-wifi5.md`,
`tests/test_swarm_w5_73_wifi5.py`.

**NAO-FLASHABLE, HW0/offline.** Nenhum rádio, tráfego, teste de
throughput/latência, toggle de offload em hardware, scan, connect,
carga de módulo/firmware, flash, reboot, UFS ou DL0.
`authorizes=false` em todo veredito, inclusive PASS. Sem push a
partir desta staging.

## Relação com w1–w4

A w1 fixou as etapas 0–7 do port; a w2 fechou o desenho do
`wlan_drv_gen4m_6899` (core empacotado, configs OS3 pinadas,
`regulatory.db` assinado, ordem de carga com LBAT); a w3 desenhou o
contrato de runtime (estados, coexistência, power, recovery); a w4
tratou de segurança e mobilidade (autenticação/PMF, credenciais,
roaming, banda/PHY, privacidade de scan). Esta lane w5 trata do eixo
seguinte — **datapath**: por quais filas o pacote anda, com que
prioridade, o que é agregado/offloaded, onde a fila para antes de
virar bufferbloat e o que pode ser medido sem vazar identidade.
Dependência dura no checker: qualquer gate G1–G4 só passa com
`prerequisite.closure_status=complete-offline` da w4 (com evidência).
Hoje a segurança segue `blocked-security`, logo nada aqui pode se
declarar validado — é contrato a satisfazer, não evidência, e nenhum
número de desempenho é afirmado.

## QoS/WMM (G1)

Conjunto exato das 4 categorias `ac-vo/ac-vi/ac-be/ac-bk`, todas
`unknown` hoje. Invariantes já no desenho honesto: mapeamento
DSCP/TID `all-to-voice` reprova sempre (priorizar tudo é não
priorizar nada) e `starvation_guard=disabled` reprova sempre.
`ac-vo`/`ac-vi` enabled exigem guarda de starvation e mapeamento
DSCP+TID `required`; `ac-vo` exige ainda admission control `required`
(voz sem admissão é só fila prioritária infinita). G1 pass exige as
4 decididas, `ac-be` enabled/verified, ≥1 verified, mapeamentos e
guarda required, admission decidido e seção verified com evidência.

## Offload e agregação (G2)

Conjunto exato: `gro`, `gso`, `tso`, `checksum-tx`, `checksum-rx`,
`amsdu-tx`, `ampdu-tx`, `block-ack` — todos `unknown`, exceto `tso`,
que só pode ser `forbidden-design`: segmentação TCP não é claim do
caminho Wi-Fi (mac80211/driver) e declarar TSO é inventar offload
que o inventário offline não provou. Dependências impostas:
`ampdu-tx` enabled exige `block-ack`; `amsdu-tx` exige `ampdu-tx` +
`block-ack`; `gso` exige `checksum-tx`. Agregação enabled exige
limites inteiros limitados (`aggregation_limit_frames` 2–64,
`aggregation_limit_bytes` 4096–1048576; bool/negativo/acima do teto
reprovam) e limite sem agregação enabled é claim solto que reprova.
G2 pass exige todas decididas (decidir contra também fecha: no
sintético, `amsdu-tx` é `disabled-design`), ≥1 verified e evidência.

## Controle de fluxo e fila (G3)

`aql=disabled`, `backpressure=none`, `drop_policy=unbounded`,
`multicast=flood-unrestricted` e `mtu=jumbo-claim` reprovam sempre —
bufferbloat e claim de MTU sem inventário não são decisões pendentes.
`tx_queues` é null ou inteiro 1–16 e `queue_limit_packets` null ou
16–4096 (bool/0 reprovam); as 4 categorias WMM enabled exigem
`tx_queues ≥ 4` (uma fila por categoria, senão o QoS da G1 é
decorativo) e AQL required exige limite de fila inteiro. G3 pass
exige filas/limite inteiros, AQL+backpressure required, drop bounded
(head/tail), multicast bounded (conversão p/ unicast ou nativo
limitado), MTU decidida (`standard-1500`/`reduced`) e evidência.

## Métricas e redação (G4)

Contadores em conjunto exato (`tx/rx-frames`, `tx/rx-drops`,
`tx-retries`, `queue-depth`), todos `unknown` hoje.
`redact_peer_identity=true` é invariante, não opção; granularidade
`per-station`/`per-ssid` reprova sempre (métrica com identidade),
`throughput_claim=invented` e histograma de latência desligado
reprovam sempre. Número de throughput/latência **nunca entra no
manifesto** (`throughput_mbps`, `latency_ms` etc. são chaves
proibidas, rejeitadas sem ecoar o valor); `measured-offline` só com
G4 pass + seção verified + evidência — e mesmo assim o número mora
na evidência, não aqui. G4 pass exige contadores decididos com
frames/drops enabled, granularidade `aggregate-only`, claim decidido
(no sintético: `no-claim`), histograma required e evidência.

## Gates e estado honesto

G0 datapath-inventory · G1 qos-wmm-policy · G2 offload-aggregation ·
G3 flow-control-buffer · G4 metrics-redaction · G5
flash-authorization (nunca passa offline). Gates monotônicos: pass
após pending/blocked reprova; pass exige evidência `rc=0` + sha256 +
ref relativa. `offline_percent` recalculado de G0–G4; `hw_percent`
sempre 0.

Manifesto atual (`manifest.json`): só G0 passa —
`offline_percent=20`, G1 pending, G2 blocked, G3–G4 pending, G5
blocked. Não é Wi-Fi funcionando nem desempenho medido no 7.3; o
placar HW não move.

## Checker fail-closed

`wifi5_checker.py` + fixtures geradas por `wifi5_gen_fixtures.py`
(2 PASS — desenho honesto e desenho completo sintético — e negativos
um por regra): `flashable`/`authorizes`/`executes` não-false (incl.
`"false"` e `0`), veredito flashable, trava sem `traffic-test`,
kernel 6.6, chave desconhecida, G5 pass, gate pulado, evidência sem
rc/sha ou com path absoluto, G1–G4 sem fecho w4, categoria/feature/
contador ausente/inventado/duplicado, DSCP/TID all-to-voice, guarda
desligada, ac-vo sem guarda/admission, TSO fora de forbidden,
A-MPDU sem block-ack, A-MSDU sem A-MPDU, GSO sem checksum, agregação
sem limite ou limite sem agregação/bool/negativo/acima do teto,
verified sem o gate, AQL/backpressure/drop/multicast/MTU
unbounded/jumbo, AQL sem limite de fila, WMM completo sem 4 filas,
métrica per-station/per-ssid, throughput inventado ou medido sem G4,
redação desligada/string, score inflado/bool, `hw_percent≠0`,
SSID/MAC/número de throughput/latência/tx-power/`country_code` no
manifesto (rejeita sem ecoar o valor). Tipos estritos: bool ≠ int.

## Próximos passos (ordem)

1. Fechar w2→w3→w4 (core empacotado, regdb, runtime, segurança) —
   sem isso G1–G4 desta lane ficam travados por construção.
2. Inventariar offline, da fonte do gen4m_6899, filas WMM/TID,
   offloads e agregação reais antes de decidir G1/G2 — nada de
   capacidade por analogia com outro SoC.
3. Decidir AQL/limite de fila, multicast e MTU no desenho (G3);
   fechar contadores agregados e histograma sem identidade (G4).
4. Janela HW futura só com OK explícito do Deivison; esta lane não
   autoriza RF, tráfego, medição de desempenho nem flash.

## Verificação

```sh
python3 lab/swarm/w5-73-wifi5/wifi5_checker.py            # PASS_OFFLINE gates=1/5
python3 lab/swarm/w5-73-wifi5/wifi5_checker.py --fixtures # todas ok
python3 -m unittest tests.test_swarm_w5_73_wifi5          # ≥12 testes
```

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
