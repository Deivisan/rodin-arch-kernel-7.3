# w1-73-placar — placar 7.3 pinado (NAO-FLASHABLE)

> ⚠️ SUPERSEDED 27/12/2026: placar atual 85,26% (162/190) @04c4667, teto 88,95%, HW 0/190 NAO-FLASHABLE — ver docs/GATES-E-PLACAR.md

Lane de placar do kernel 7.3 (rodin / MT6899). **NAO-FLASHABLE**: zero
flash/reboot/UFS/GPT/DL0, G5 `blocked`, sem OK do Deivison nada muda.

## Placar

| eixo | valor | conta |
|---|---|---|
| offline | **28,42%** | 54/190 células provadas offline |
| HW | **0%** (HW 0/190) | nenhuma prova em hardware no 7.3 |

Fonte: inventário do trabalho 7.3 preservado (277 stagings), registrado no
README do repo. Esta lane **não** re-audita subsistema nenhum: os 21 da
matriz da metodologia (boot-dt, clocks, pinctrl, iommu-smi, display, gpu,
touch, audio, modem-ccci, wifi-bt, camera, sensores, termica-lvts, charger,
usb, ufs, suspend, opp-cpufreq, nfc, fingerprint, gps-connsys) ficam
`not-reaudited`, sem evidência inventada.

## Regra

Número só sobe (ou desce) com prova auditada em lane própria do subsistema.
O checker (`lab/swarm/w1-73-placar/check_placar.py`) é fail-closed e pina a
baseline: numerador, denominador, percentual recomputado
(`round(100*n/d, 2)`), HW ≤ offline, tipos estritos (bool ≠ int, string
`"28.42"`/`"false"` rejeitada), matriz de 21 subsistemas exata, gates
G0–G5 com G5 `blocked`, evidência só relativa com `rc=0` e sha256 completo
ou `null`, chaves desconhecidas rejeitadas. Subir o placar exige atualizar
baseline + score juntos, com a prova que justifica — nunca só o percentual.

## Gates

G0 inventory `pass-offline` (este doc); G1–G4 `pending`; G5
flash-authorization `blocked`.

## Verificação

```sh
python3 lab/swarm/w1-73-placar/check_placar.py
python3 -m unittest tests.test_swarm_w1_73_placar -v
# ou: lab/swarm/w1-73-placar/run.sh
```

Fixtures: 2 pass + 33 fail em `lab/swarm/w1-73-placar/fixtures/`
(inflação, HW inventado, bool/string/negativo, denominador trocado/zero,
baseline adulterada, subsistema removido/duplicado/verificado sem prova,
G5 pass, gate pulado, evidência rc≠0/sha curto/path absoluto, vazio…).
