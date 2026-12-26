# orch4 thermal/LVTS — auditoria da consolidação 7.3 (HEAD e2325e3)

**NAO-FLASHABLE, HW=0, `authorizes_flip=false`.** Somente leitura na
worktree `orch4-power`; entregas neste staging, sem push/merge.
Zero flash/reboot/UFS/DL0/atuação de carga. Nenhum trip/cooling-map
inventado.

## Estado medido

- `mt6899.dtsi:436` — `lvts: thermal-sensor@10315000`,
  `compatible="mediatek,mt6899-lvts"`, `#thermal-sensor-cells=<1>`,
  regs `0x10315000/0x10316000/0x19004000/0x13ff0000` (0x1000 cada),
  SPIs 892/893/290/656, `status="disabled"`. Sem clocks/resets/
  nvmem-cells (calibração `lvts_e_data1..9` não descrita).
- `mt6899.dtsi:853` — `thermal-zones`: **29 zonas**, canais LVTS
  0–28 únicos (soc-max, 4×little, 6×medium, 2×big, 4×dsu,
  4×soc-top, 4×soc-bot, apu-a0, gpu0–2), trip único vendor
  **119000 mC / histerese 2000 mC**, polling 0/0, 1 critical
  (soc-max) + 28 passive.
- Cooling: **0** `cooling-maps`/`cooling-device`/`#cooling-cells`
  reais no DTS (só menção em comentário). `thermal-sensors` só
  referencia `&lvts N`; consys declara `#thermal-sensor-cells=<0>`
  mas nenhuma zona o usa.
- Exatamente **1** `status="okay"` real em todo o DTS: `&uart0`
  (`mt6899-rodin.dts:149`). A outra ocorrência é comentário.
- `drivers/` não tem `thermal/`; defconfig liga
  `MTK_LVTS_THERMAL=m`, `MTK_THERMAL=m`, `GENERIC_ADC_THERMAL=m`,
  `CPU_THERMAL/DEVFREQ_THERMAL/GOV_POWER_ALLOCATOR=y` e também
  `THERMAL_EMULATION=y` + `THERMAL_GOV_USER_SPACE=y`.

## Achados

1. **Sem proteção térmica alguma hoje — e o comentário sugere o
   contrário.** Com o LVTS disabled e sem driver para o compatible,
   nenhuma zona registra; o trip critical de soc-max nunca é
   avaliado. O comentário em `mt6899.dtsi:499` chama soc-max de
   "vendor shutdown guard", o que só vale no vendor 6.6. Correção
   de redação no patch deste staging. Qualquer boot futuro (com OK
   do Deivison) roda **sem** guarda térmica de software até o port
   do LVTS — isso precisa estar explícito no gate, não implícito.
2. **Comentário órfão.** O bloco que explica as thermal-zones está
   na linha ~499, dentro do `soc{}`, seguido de
   `#include "mt6899-iommu-smi.dtsi"`; as zonas reais estão ~350
   linhas depois, na raiz (853). Quem lê o comentário procura as
   zonas no lugar errado. Patch move o bloco para cima de
   `thermal-zones` com a redação corrigida do achado 1.
3. **Nó LVTS é placeholder descritivo, não probe-ready.** O driver
   upstream `lvts_thermal.c` (CONFIG_MTK_LVTS_THERMAL) casa com
   mt8186/8188/8192/8195/8196/7987/7988 (mt6983 ap/mcu em review
   2026-12) — **não há `mediatek,mt6899-lvts` upstream**. E o
   binding `mediatek,lvts-thermal.yaml` exige clocks/resets/
   nvmem-cells e domínios ap/mcu separados; aqui há 1 nó com 4 regs
   e 29 canais. Flip para `okay` não proba: falta port de driver
   (domínios, calibração efuse, mapa canal→sensor) a partir da
   fonte vendor primária. Não copiar compatible de outro SoC.
4. **Superfície de escrita userspace ligada com HW=0.**
   `THERMAL_EMULATION=y` (emul_temp gravável) e
   `THERMAL_GOV_USER_SPACE=y` estão inertes só porque a zona não
   registra; sobrevivem esquecidas a um flip futuro e podem
   disparar o critical sem temperatura real. Fragmento de config
   neste staging desliga as duas. O checker bloqueia se voltarem.
5. Sem achado em: cardinalidade/canais/nomes das zonas, valores de
   trip (vendor, não inventados), ausência de cooling-maps
   (correta — vendor shipa 0), único okay = uart0.

## Entregas e integração sugerida

- `scripts/check-rodin-thermal-lvts-disabled.py` → `scripts/`
  (fail-closed, multi-erro, exit 0/1/2, JSON, authorizes_flip=false).
  Contra a árvore atual ele **FAIL** com exatamente
  `CONFIG_ESCRITA_USERSPACE_ON` ×2 (achado 4) + warnings do
  achado 3 — prova de que o achado é real, não cosmético.
- `config/rodin-thermal-lvts.fragment` → aplicar substituindo as
  linhas no `rodin_defconfig` + re-rodar olddefconfig (round-trip).
- `patches/0001-*.patch` → comentário das zonas (achados 1–2);
  só comentário, zero mudança de nó/propriedade.
- `tests/test_thermal_lvts_checker.py` → `tests/` (positivo com
  fragmento aplicado em cópia temporária + negativos).
