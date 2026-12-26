# w2-73-wifi2 — closure do Wi-Fi gen4m no 7.3 (rodin/MT6899)

Owns: `lab/swarm/w2-73-wifi2/**`, `docs/swarm/w2-73-wifi2.md`,
`tests/test_swarm_w2_73_wifi2.py`.

**NAO-FLASHABLE, HW0/offline.** Nenhum rádio, carga de módulo/firmware,
scan, flash, reboot, UFS ou DL0. `authorizes=false` em todo veredito,
inclusive PASS. Sem push a partir desta staging.

## Relação com a w1-73-wifi

A w1 fixou as etapas 0–7 do port (inventário → carga/coexistência) com
o manifesto bloqueado na etapa 0. Esta lane w2 aprofunda o fecho que a
w1 deixou genérico, usando o inventário offline já medido no 6.6.166
(bloco K: closure de módulos; bloco T: manifesto de firmware).
**Nada disso prova o 7.3** — é o desenho que o port precisa satisfazer,
não evidência de hardware.

## O fecho (fatos pinados)

- Driver candidato: `wlan_drv_gen4m_6899` (device-module externo,
  `WLAN_VENDOR_MEDIATEK=n`), atrás de `conninfra` →
  `wmt_chrdev_wifi_connac2`. Variantes de outro SoC presentes no dir
  (`gen4m_6897/6985/6989/6991`, `wmt_chrdev_wifi_connac3`, `wmt_drv`)
  são proibidas na ordem de carga — o checker reprova qualquer uma.
- Core upstream `cfg80211/mac80211/rfkill/libarc4`: no inventário
  6.6.166 estão `=m` no config mas os `.ko` core não estavam
  empacotados nos artifacts, então o gen4m não resolve `cfg80211`.
  No manifesto isso é `m-unpackaged` e bloqueia o G1; G1 só passa com
  `y` ou `m-packaged` nos quatro.
- Configs OS3 pinadas por tamanho exato: `BT_FW.cfg` 999 B,
  `connfem.cfg` 0 B (intencional), `conninfra.cfg` 31 B,
  `wifi.cfg` 2282 B. O `wifi.cfg` do OS4 (2334 B, sha diferente)
  reprova — trocar de pin é decisão explícita, não drift silencioso.
  `pinned` exige sha256; tamanho certo com sha pendente é `pending`.
- `WIFI_RAM_CODE*` é esperado **ausente** (caminho EMI): declarar o
  blob presente é claim falso e reprova.
- `REQUIRE_SIGNED_REGDB=y`: `regulatory.db` só conta em par com
  `regulatory.db.p7s` e fonte oficial; db sem assinatura ou de
  extração vendor reprova. Sem o par, G3 não passa.
- Ordem topológica: `connscp/connfem` → `conninfra` →
  `wmt_chrdev_wifi_connac2` → `wlan_drv_gen4m_6899` → `bt_drv_6899`
  (com `bluetooth` antes do BT e core antes do gen4m). G4 (carga)
  exige ainda `pmic_lbat_service` antes do gen4m — o gate LBAT do
  bloco K: sem provider de low-battery válido, não sobe RF.

## Gates e estado honesto

G0 inventory-closure · G1 core-stack-packaging · G2 driver-variant ·
G3 firmware-regdb · G4 load-order-lbat · G5 flash-authorization
(nunca passa offline). Gates monotônicos: pass após pending/blocked
reprova; pass exige evidência `rc=0` + sha256 + ref relativa.
`offline_percent` é recalculado dos gates G0–G4; `hw_percent` é
sempre 0 nesta lane.

Manifesto atual (`manifest.json`): só G0 passa — `offline_percent=20`,
G1 blocked (core `m-unpackaged`), G2–G4 pending (driver `unverified`,
sha das configs pendente, regdb ausente), G5 blocked. É desenho
coerente, não Wi-Fi funcionando no 7.3; o placar HW não move.

## Checker fail-closed

`check_wifi2.py` + 47 fixtures geradas por `gen_fixtures.py`
(2 PASS — desenho honesto e desenho completo sintético — e 45 FAIL):
`flashable`/`authorizes`/`executes` não-false (incl. `"false"` e `0`),
veredito flashable, trava sem `rf-on`, kernel 6.6, chave desconhecida,
G5 pass, gate pulado, evidência sem rc/sha ou com path absoluto, core
`m-unpackaged` com G1 pass, variante proibida, módulo fora do fecho,
ordem violada/duplicada, gen4m sem `wmt_chrdev`, BT antes do gen4m,
G4 sem LBAT, `WLAN_VENDOR_MEDIATEK=true` com gen4m, driver verificado
sem G2, tamanho fora do pin (incl. OS4), `pinned` sem sha,
`WIFI_RAM_CODE` presente, regdb sem `.p7s`/fonte vendor, score
inflado/bool, `hw_percent≠0`, SSID/MAC/tx-power no manifesto
(rejeita sem ecoar o valor). Tipos estritos: bool ≠ int em tudo.

## Próximos passos (ordem)

1. Decidir o empacotamento do core no 7.3 (`=y` ou `.ko` core no
   pacote) e fechar G1 offline com evidência de build.
2. Pinar sha256 das 4 configs OS3 na fonte e trazer
   `regulatory.db`+`.p7s` oficiais p/ o path efetivo (G3).
3. Validar a ordem de carga e o gate LBAT em mini-build/rootfs
   offline (G4), ainda sem hardware.
4. Janela HW futura só com OK explícito do Deivison; esta lane não
   autoriza RF, carga de firmware nem flash em hipótese alguma.

## Verificação

```sh
python3 lab/swarm/w2-73-wifi2/check_wifi2.py            # PASS_OFFLINE gates=1/5
python3 lab/swarm/w2-73-wifi2/check_wifi2.py --fixtures # 47/47
python3 -m unittest tests.test_swarm_w2_73_wifi2        # 15 testes
```

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
