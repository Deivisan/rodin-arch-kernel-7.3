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
- Shapes standalone (`mt6899-rodin-display-ports-shape.dts`,
  `mt6899-rodin-panel-o10-shape.dts`): staging p/ dtc, fora do
  `Makefile.rodin` (só `mt6899-rodin.dtb`) e sem `#include` na série.
  Cada um define stubs `mt6368_vio28`/`mt6368_vibr` e um panel
  `status="disabled"` com `vio18-supply`/`vibr30-supply` — unidade de
  tradução separada, **não** é definição duplicada nem consumidor
  real (não entra no DTB da série). O checker trata shape assim só
  enquanto ele não for incluído nem buildado; always/boot-on em stub
  de shape reprova sempre, consumidor só-no-shape nunca satisfaz
  prova/decisão, e stub de rail desconhecido, duplicado no mesmo
  shape ou referência sem stub no próprio shape reprovam.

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

## Reauditoria 2026-12-26 (lane power 03/10, HEAD `2cab468`)

Mapa reconferido na árvore atual: segue **23 rails, 0 consumidores
reais, 0 always/boot-on, `&spmi`/`&mt6368` disabled** — nenhuma
mudança de DTS nesta lane. O checker foi endurecido (brace-matched,
scan de todos os `*.dts(i)/.dtso` de `mediatek/`, não só `mt6899*`)
após 6 furos provados por mutação contra a versão anterior, todos
passando com rc=0 antes e rejeitados agora:

1. Override tardio `&mt6368 { status = "okay"; }` após o bloco
   disabled (DTS: o último vence) — agora todo `status` de
   `&spmi`/`&mt6368` em qualquer arquivo tem de ser `disabled`, e
   `/delete-property/ status` reprova.
2. `regulator-always-on` stray mascarado por um atribuído no mesmo
   arquivo — agora cada ocorrência tem de estar direto num bloco
   de rail, senão reprova.
3. Consumidor em nó `status = "disabled"` contando como real (não
   probe, não segura o rail contra o `regulator_init_complete`) —
   agora só consumidor **enabled** satisfaz always-on/dispensa a
   linha de decisão; consumidor disabled é só reportado.
4. Linha de decisão duplicada, de rail desconhecido ou
   `future-consumer:` vazio — agora reprovam; prova de always-on
   exige evidência com ≥3 palavras (não `x`).
5. Rail definido 2x (label duplicado) — agora reprova, idem
   `regulator-name` ≠ label e min > max (definição e override).
6. Always-on/consumidor em arquivo fora do glob `mt6899*` invisível
   — scan cobre todo o diretório `mediatek/`.

Limite conhecido: merge entre arquivos não é modelado — um
consumidor enabled cujo pai é desabilitado por override em outro
arquivo ainda conta como enabled (direção conservadora só para
always-on com prova; a decisão registrada continua exigida até o
consumidor existir enabled no mesmo bloco). Flip de
`&spmi`/`&mt6368` segue proibido sem driver portado/medido e OK do
Deivison. NAO-FLASHABLE, HW=0.
