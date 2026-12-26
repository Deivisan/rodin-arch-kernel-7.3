# STAGING — lane power 3/8 LVTS MT6899 (Linux 7.3 rodin)

Base somente leitura: `orch4-power2` main `cce2bc1`, worktree
limpa ao final. **NAO-FLASHABLE, HW=0, authorizes_flip=false.**
Sem push/branch remota/merge, zero flash/reboot/UFS/DL0.
Nenhum offset/trip/cooling inventado.

## Fatos lidos na fonte (mt6899.dtsi cce2bc1)

- `lvts: thermal-sensor@10315000`, `compatible="mediatek,mt6899-lvts"`,
  `#thermal-sensor-cells=<1>`, regs `0x10315000/0x10316000/
  0x19004000/0x13ff0000` (0x1000), SPIs 892/893/290/656,
  `status="disabled"`. Sem clocks/resets/power-domains/nvmem-cells;
  comentário DTS cita calibração vendor `lvts_e_data1..9` não descrita.
- 29 thermal-zones, canais `&lvts 0..28`, trip vendor único
  119000 mC/histerese 2000/polling 0, 0 cooling-maps reais.
- Árvore sem `drivers/thermal/` e sem binding LVTS; defconfig
  `MTK_LVTS_THERMAL=m` (upstream, outros SoCs, sem match mt6899),
  `THERMAL_EMULATION=y` + `THERMAL_GOV_USER_SPACE=y` (superfície
  de escrita — fragmento desliga). Auditoria prévia em
  `lab/orch4-power/thermal-lvts/` conferida e reaproveitada.

## Entrega (path-final, espelha árvore kernel)

Esqueleto fail-closed: probe só inspeciona existência de
propriedades DT (nvmem-cells/clocks/resets/power-domains, sem
adquirir provider) e retorna `-ENODEV` via guard incondicional —
mesmo com gates/DT flipados. Zero ioremap/read/write HW, zero
IRQ/clock/reset/nvmem, zero zona/cooling/temperatura reportada.
Símbolo próprio `MTK_MT6899_LVTS_THERMAL` (não colide com
upstream), sem default, config off. Binding novo com
`additionalProperties: false` só com propriedades já descritas.

| arquivo | linhas | sha256 |
|---|---:|---|
| `drivers/thermal/mt6899-lvts.c` | 76 | `1180d6d2264443603177039f330d8e8a6b28b8af6ec5299335f59a20d918da24` |
| `drivers/thermal/mt6899-lvts.h` | 114 | `64c157f4786742fda5d023f0308829c0d86e9279b9a422fd247bb91a10483a3a` |
| `drivers/thermal/Kconfig.mt6899-lvts` | 29 | `5d6879cfaeba9cfac31e9d3e90e53a0d5b688b6096d9691ca45cfa86c76e8e2e` |
| `drivers/thermal/Makefile.mt6899-lvts` | 2 | `0d52bab80192cd9f35b1b5bad3400e581f6bda91323e99466deb2aacc3472ef3` |
| `arch/arm64/configs/rodin-73-lvts.config` | 22 | `5019ed749fa74b07d19c094c3d79c61be70dabbc6f7c623a66a905f4959bc9f2` |
| `Documentation/devicetree/bindings/thermal/mediatek,mt6899-lvts.yaml` | 64 | `4313b2cb50a959952a468c6d2ff7fb24d4faff2b93b97abebcaa3aedace25a4e` |
| `scripts/check-lvts-mt6899.py` | 173 | `2d581fc9a17d31cdb7ed6f3754243a36dfc4c1733729074777f9b987b2198bc9` |
| `tests/test_lvts_mt6899.py` | 165 | `02fd1baeafadf23883a81573985ce6a79ee29218a4f18bb2f3acb5c951ac7d40` |
| `tests/host_test.c` | 41 | `0170ef4b4058a842403e6df1273900496ce7a5f675b15306c680542c27b778c8` |
| `STAGING.md` | — | (este manifesto; hash fora dele) |

Integração sugerida: copiar paths finais, fundir fragmentos
Kconfig/Makefile nos arquivos reais, merge_config + olddefconfig
round-trip no host de build. Não flipar nó nem símbolo.

## Provas (busca timeout 30 / teste timeout 60)

- Checker vs DTS real: exit 0, `zones=29, errors=[], warnings=[],
  authorizes_flip=false`.
- `timeout 60 python3 -B -m unittest discover -s tests -v` →
  **11 testes OK** (positivo fixture+DTS real, host C
  `-Wall -Wextra -Werror` guard sempre `-ENODEV` incl. gates
  flipados/NULL; negativos: writel, cooling register, gate
  true, config `=y`/`"false"`, Kconfig default y, binding
  aberto, DTS okay/cooling/canal duplicado, ilegível exit 2).
- `py_compile` OK, YAML parse OK, delta sem IP/caminho-home/
  segredo/.pyc, worktree `cce2bc1` limpa.

## Gaps (port real, fora desta lane)

Calibração efuse `lvts_e_data1..9` (provider+decodificação),
clocks/resets/power-domains, mapa de registradores e fórmula
de conversão, domínios ap/mcu vs nó único, validação HW e OK
explícito do Deivison. Sem isso não há sensor nem proteção
térmica de software — as 29 zonas seguem inertes.

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
