# Lane 39 — LVTS MT6899: calibração vendor + cooling (evidência no repo)

NAO-FLASHABLE, HW=0, sem push. Gate anti-flip sobre a lane 08
estrutural. Nenhum valor de eFuse foi lido/transportado; só a
**forma** documentada. Sem prova HW, tudo segue off/gate:
nó `disabled`, config off, gates `false`, driver `-ENODEV`,
zero cooling-maps. Não há proteção térmica ativa neste estado.

## Fontes já no repo (lidas nesta lane)

| Fonte | SHA-256 | O que prova |
|---|---|---|
| auditoria vendor interna (fonte não pública) — thermal-audit | `127d7929a5b0725a62f2bfb02425bd4749193067897a99b3d4848b9eaceca929` | vendor `soc_temp_lvts.c` (pinado `26f64bc5…`), 9 células/29 words, provider `mediatek,devinfo`, fallback default, 29 zonas, zero cooling-maps |
| auditoria vendor interna (fonte não pública) — shape-and-math | `eaf98efbfcbb695439ad55421be0b959a272561b4325cb154079d084eeb11160` | comprimentos exatos por célula, defeito de redistribuição, overflow `280000*count_r/14437` |
| `rodin-arch-kernel-6.6/drivers/thermal/mediatek/lvts_thermal.c` | `9431e012f1c379d15c23b61e1f1e317d7b1830499dbaf17ba82ec275994a8e30` | upstream LVTS (outros SoCs, sem match MT6899): lê células nvmem por nome e concatena; não é o driver vendor MT6899 |
| staging lane08 `22-ci-fix/wt/arch/arm64/boot/dts/mediatek/mt6899.dtsi` | `2eb626925ff215dcc71b7a16398e252c6f9459477dd4da8a2b289b58eebe825d` | nó LVTS disabled, 29 zonas canais 0..28, trip 119000 mC/hist. 2000/polling 0, zero cooling |
| staging lane08 `drivers/thermal/mt6899-lvts.c` | `1180d6d2264443603177039f330d8e8a6b28b8af6ec5299335f59a20d918da24` | esqueleto fail-closed `-ENODEV` |
| staging lane08 `scripts/check_lvts_calib_cooling.py` | `66b1ac29f31fea45c6267920f9870f8d4d63a53c0448958eee600c62dca7ea2d` | gate lane 08 (base desta lane) |

## Calibração vendor (forma, não valores)

- 9 células nvmem `lvts_e_data1..9`, provider
  `mediatek,devinfo` em `/efuse@11f10000` (não o nvmem PMIC
  dos NTCs). O nó 7.3 **não** referencia as células.
- Comprimentos descritos nas duas DTBs arquivadas, em ordem:
  **52, 8, 4, 12, 20, 4, 4, 8, 4 bytes = 116 bytes / 29 words**.
- O parser vendor concatena words completas sem exigir
  comprimento por célula: bloco curto desloca todos os
  coeficientes seguintes; total igual com redistribuição
  também corrompe. Por isso a prova lane 39 exige
  comprimento exato por célula, não só o total.
- Conjunto all-zero dispara fallback de coeficientes default
  (`mt6899_check_cal_data`): temperatura plausível via
  fallback **não** prova die calibrado. Prova exige
  `fallback_active: false` explícito.
- Termo vendor `280000 * count_r / 14437` (count_r 16 bits)
  estoura u32 a partir de `count_r=15340`; o oráculo em
  `lab/lvts39-calib/lvts39_calib_shape.h` promove a u64. Não é conversão
  de temperatura nem coeficiente aplicado.
- Ainda sem prova: valores/validade das células na unidade,
  vínculo do provider, prontidão SPM/firmware, IRQ/proteção,
  leitura HW. Logo: **calibração não provada, gate fechado**.

## Cooling (sem inventar)

- Vendor: **zero `cooling-maps`** nas 29 zonas e nenhum
  `#cooling-cells` em nó de CPU (auditoria da DTB base +
  comentário medido no DTS 7.3). Política vendor/firmware de
  limitação é outra camada, sem evidência independente aqui.
- Esta lane **não** cria cooling-map, cooler, trip novo nem
  governador. Zona passiva sem mapa é inerte; o critical de
  119 °C não dispara sem sensor real.
- Qualquer cooling-map futuro exige, simultaneamente:
  calibração exata HW-validada (forma acima + fallback
  inativo) + cooler HW-validado idêntico ao alvo do mapa +
  OK explícito do Deivison. Sintaxe perfeita não é prova.

## Entrega lane 39

- `scripts/check_lvts39_calib_cooling.py` — gate anti-flip
  com prova v39 (forma exata + provider + fallback);
  `authorizes_flip` sempre `false`, `hw: 0`,
  `flashable: false`.
- `tests/test_lvts39_calib_cooling.py` — 22 testes
  (positivos inertes + negativos de flip/cooling/prova).
- `lab/lvts39-calib/lvts39_calib_shape.{h,c}` + `host_test_lvts39.c` +
  `Makefile` — validador de forma/fallback e oráculo
  aritmético, sem acesso a HW; objeto buildado na máquina local de build
  (`-j12`, `nice -n 10`, `flock`).
- Staging estrutural continua sendo o da lane 08
  (`22-ci-fix/wt`); esta lane não duplica nem altera driver,
  DTS, binding ou config. Sem push.
