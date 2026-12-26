# MT6368 — mapa de consumidores dos 23 rails (rodin / MT6899, kernel 7.3)

Estado medido em `main cce2bc1` (worktree orch4-power2, somente leitura),
NAO-FLASHABLE, HW=0. Checker: `scripts/check-rodin-mt6368-rail-consumers.py`.

## Números (comentários removidos antes de contar)

- Rails definidos em `mt6899.dtsi` (`second-pmic@5`, `status="disabled"`): **23**.
- Consumidores reais (`*-supply = <&mt6368_*>` fora de comentário): **0/23**.
- Rails com apenas override de board em `mt6899-rodin.dts`
  (`&mt6368_vio28` 1,8 V, `&mt6368_vibr` 3,0 V — constraint, **não** é
  consumidor): **2**. Ou seja: **21 rails sem sequer referência** fora da
  definição, e 23/23 sem consumidor real.
- `regulator-always-on`/`regulator-boot-on` em código DTS: **0** (o
  always-on do vendor em VUSB/VANT18 foi deliberadamente removido, ver
  comentário em `mt6899.dtsi`; o do SX9373 em VRF18_AIF também não foi
  copiado, ver `mt6899-sensors.dtsi`).
- Labels pendurados (`&mt6368_*` sem definição): **0**. As lanes que
  citam supplies futuros (apu/fingerprint/touch/storage/sensors) os
  mantêm só em comentário — correto, phandle pendurado não compila.

## Risco: desligamento pelo regulator core

Hoje o risco é **zero por construção**: sem driver SPMI/MT6368 portado e
com `&spmi`/`&mt6368` disabled, nenhum rail é registrado no regulator
core e o estado deixado pelo bootloader não é tocado.

O risco nasce no flip: se o driver probe com full constraints
(`regulator_has_full_constraints()`), o core desabilita em
`late_initcall` (`regulator_init_complete`) todo rail sem consumidor,
sem `regulator-always-on` e sem `regulator-boot-on` que o bootloader
tenha deixado ligado. Com 23/23 rails sem consumidor, isso pode derrubar
rail que alimenta bloco ainda não descrito (ex.: bucks de CPU/APU/modem,
VUSB, VANT18, VEFUSE) — falha silenciosa, sem erro de probe. Por isso:
nenhum flip de `&spmi`/`&mt6368` antes de (a) cada rail ter consumidor
real ou decisão registrada abaixo, e (b) always-on/boot-on só com prova
(linha `always-on-proof: <rail> <evidência>` neste arquivo + consumidor
real) — "o vendor fazia" não é prova.

## Mapa e decisão registrada por rail

Evidência = citação em comentário da árvore atual (consumidor futuro
pretendido, ainda sem phandle) ou `sem-evidencia-na-arvore`.

| rail | evidência de consumidor futuro | decision: token | nota |
|---|---|---|---|
| mt6368_vbuck1 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | buck 0,3–1,19375 V; dono desconhecido, não presumir CPU |
| mt6368_vbuck2 | mt6899-apu.dtsi: vapu de apu_top_3 (apu-iommu em mt6899-iommu-smi.dtsi) | decision: future-consumer:apu | só em comentário; mt6363_* citados não existem na árvore |
| mt6368_vbuck3 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | idem vbuck1 |
| mt6368_vbuck4 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | idem vbuck1 |
| mt6368_vbuck5 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | idem vbuck1 |
| mt6368_vbuck6 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | idem vbuck1 |
| mt6368_vusb | mt6899.dtsi: vendor always-on removido | decision: vendor-always-on-dropped | reintroduzir exige always-on-proof + consumidor USB |
| mt6368_vaux18 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | 1,8–3,3 V |
| mt6368_vrf13_aif | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | RF/AIF pelo nome; sem nó AP na árvore |
| mt6368_vrf18_aif | mt6899-sensors.dtsi: SX9373 SAR, vendor força always-on 1,8 V | decision: vendor-always-on-dropped | sem nó AP; nada energiza rail sem driver portado |
| mt6368_vant18 | mt6899.dtsi: vendor always-on removido | decision: vendor-always-on-dropped | idem vusb |
| mt6368_vibr | mt6899-rodin.dts override 3,0 V; panel vibr30 + fingerprint vibr-supply (comentário) | decision: board-constraint-only | constraint ≠ consumidor; flip exige -supply real |
| mt6368_vio28 | mt6899-rodin.dts override 1,8 V; panel vio18 + sensors pwm-supply (comentário) | decision: board-constraint-only | idem vibr |
| mt6368_vfp | mt6899-fingerprint.dtsi: vfp-supply (comentário) | decision: future-consumer:fingerprint | lane fingerprint disabled |
| mt6368_vtp | mt6899-touch-*.dtsi: iovdd 1,8 V (comentário) | decision: future-consumer:touch | focaltech/goodix, ambos disabled |
| mt6368_vmch | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | storage cita vmch_eint_*/vmc, não vmch |
| mt6368_vmc | mt6899-storage.dtsi: mmc1 (comentário) | decision: future-consumer:mmc1 | storage disabled; UFS é boot, não tocar |
| mt6368_vaud18 | docs/swarm audio: codec mt6368, 0 users | decision: future-consumer:audio-codec | sem playback (trava DL0/FS19xx) |
| mt6368_vcn33_1 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | nome sugere connsys, sem prova na árvore |
| mt6368_vcn33_2 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | idem vcn33_1 |
| mt6368_vefuse | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | efuse: nunca energizar sem prova |
| mt6368_vmch_eint_high | mt6899-storage.dtsi: mmc1/mmc2 (comentário) | decision: future-consumer:mmc | idem vmc |
| mt6368_vmch_eint_low | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | par do eint_high, sem citação |

Contagem de decisões: keep-disabled-no-consumer=12, future-consumer=6
(vbuck2, vfp, vtp, vmc, vaud18, vmch_eint_high),
board-constraint-only=2, vendor-always-on-dropped=3.
Total 23 — o checker reprova rail sem consumidor e sem linha aqui.

## Proposta path-final (sem referenciar label inexistente)

1. Este mapa em `docs/power/mt6368-rail-consumers.md` (decisão registrada).
2. `scripts/check-rodin-mt6368-rail-consumers.py` fail-closed (regras no
   docstring) + `tests/test_check_rodin_mt6368_rail_consumers.py`.
3. Nenhuma mudança em DTS: nenhum `-supply` novo, nenhum always-on —
   consumidor só entra junto com o driver da lane dona, referenciando
   label já definido acima.
