# STAGING — orch4 thermal/LVTS (Linux 7.3 rodin/MT6899)

Base auditada (somente leitura): `orch4-power` branch
`orq4-power-local`, HEAD `e2325e3`, worktree limpa ao final.
**NAO-FLASHABLE, HW=0, authorizes_flip=false.** Sem push, sem merge,
sem edição na worktree, zero flash/reboot/UFS/DL0/carga. Nenhum
trip/cooling-map inventado.

## Arquivos (paths finais neste staging)

| arquivo | linhas | sha256 |
|---|---:|---|
| `scripts/check-rodin-thermal-lvts-disabled.py` | 206 | `2705e522629023830a0defab1e406063f02923854cea834f9975904e321f2a44` |
| `tests/test_thermal_lvts_checker.py` | 137 | `57d4cc6c201be131434471ddd571943c88715358f30f58308c8066f160d31169` |
| `config/rodin-thermal-lvts.fragment` | 30 | `3310b4d316eb66397345099f6fdc5ce3ba92805b0a7d0d96971c5f4919fc88e1` |
| `patches/0001-arm64-dts-mt6899-mover-comentario-thermal-zones.patch` | 56 | `fd107b674e5f1624a33f8d302c8058621ed4262c6ba261fb1e73d0a142d3b59f` |
| `docs/thermal-lvts-audit.md` | 78 | `fdc071d097411358fdd2d4627b2abfa35aa7ecfae1108359d28f3079564da32c` |
| `STAGING.md` | — | (este manifesto; hash fora dele) |

Destino sugerido na integração: checker→`scripts/`, teste→`tests/`,
fragmento aplicado por substituição em `rodin_defconfig`
(+ olddefconfig round-trip), patch via `git apply` (-p1 verificado),
doc→`docs/`.

## Achados (detalhe em docs/thermal-lvts-audit.md)

1. **Sem guarda térmica de software hoje**: LVTS disabled + sem
   driver p/ `mediatek,mt6899-lvts` ⇒ nenhuma das 29 zonas registra,
   trip critical soc-max (119000 mC) nunca avaliado; comentário
   atual chama de "shutdown guard" (só vale no vendor 6.6).
2. **Comentário órfão** das thermal-zones em `mt6899.dtsi:499`
   (dentro do soc, antes de include iommu); zonas reais em :853.
   Patch move+corrige (só comentário).
3. **Nó LVTS não é probe-ready**: upstream `lvts_thermal` não tem
   mt6899 (mt8186/8188/8192/8195/8196/7987/7988; mt6983 em review);
   nó único 4 regs/29 canais sem clocks/resets/nvmem-cells vs
   binding ap/mcu. Flip não proba; falta port da fonte vendor.
4. **Escrita userspace ligada com HW=0**: `THERMAL_EMULATION=y` +
   `THERMAL_GOV_USER_SPACE=y` no defconfig — inertes só porque a
   zona não registra; fragmento desliga, checker bloqueia retorno.
5. OK medido: 29 zonas canais 0–28 únicos, trip vendor
   119000/2000, polling 0, 1 critical+28 passive, cooling-maps=0
   real, `thermal-sensors` só `&lvts`, único okay = `&uart0`.

## Provas executadas (timeout 30 busca / 60 teste)

- Checker na árvore real: **exit 1**, blockers exatamente
  `CONFIG_ESCRITA_USERSPACE_ON:CONFIG_THERMAL_EMULATION=y` e
  `...GOV_USER_SPACE=y`; warnings LVTS sem clocks/resets/nvmem,
  MTK_LVTS sem compatible upstream, power-allocator sem cooler.
  zones=29, channels=0..28, authorizes_flip=false.
- `timeout 60 python3 -B -m unittest -v tests.test_thermal_lvts_checker`
  → **9 testes OK** (positivo c/ fragmento em cópia temp; negativos:
  lvts okay, cooling-map inventado, trip 85000, canal duplicado,
  2º okay uart1, config duplicada/malformada `"false"`, ilegível
  exit 2, árvore real FAIL no achado).
- Patch: `git apply --check` + apply em cópia fresca, resultado
  idêntico ao esperado (APPLY-P1-OK). Só comentário.
- `py_compile` checker+teste OK; delta sem IP/caminho-home/segredo
  (grep só casou variável `token`); sem .pyc no staging;
  `git status` da worktree vazio, HEAD `e2325e3` intacto.
- Vendor local build machine: 2 consultas RO estreitas via ssh-tailnet não
  localizaram a árvore vendor no caminho esperado; auditoria não
  dependeu disso (fonte primária local + binding upstream citado
  na doc). Nenhuma escrita remota.

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
