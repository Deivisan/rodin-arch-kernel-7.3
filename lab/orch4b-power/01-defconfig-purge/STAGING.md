# Lane power 1/8 — defconfig purge fail-closed (orch4b/01)

Kernel 7.3 rodin MT6899, **NAO-FLASHABLE, HW=0**. Base lida (só leitura,
não editada): worktree `orch4-power2`, main `cce2bc1`. Sem push, sem
branch remota, sem merge/flash/reboot/UFS/DL0. Staging isolado com
arquivos em path-final + patch real.

## Auditoria (medido na base)

`rodin_defconfig`: 1473 linhas, 788 `=y` + 532 `=m` (seed arm64+GKI
vendor). Fragmentos `*.config` são fail-closed, mas o defconfig
divergia deles em atuação de power — merge de fragmento corrigia só
se fundido por último; o defconfig sozinho ligava:

| Categoria | Achado na base | Correção |
|---|---|---|
| Thermal userspace | `THERMAL_EMULATION=y`, `THERMAL_GOV_USER_SPACE/BANG_BANG/POWER_ALLOCATOR=y`, `CPU/IDLE/DEVFREQ_THERMAL=y`, `THERMAL_NETLINK=y` | todos `is not set`; sensores `MTK_THERMAL/MTK_LVTS/GENERIC_ADC=m` ficam (leitura, DTS disabled) |
| Charger/gauge | `CHARGER_BQ25980=y` (vendor é BQ25985 — peça errada, charge-pump), `BQ25890/MT6360/RK817=m`, `BATTERY_SBS/MAX17042=m`, `BATTERY_BQ27XXX=y` **sem `_I2C`** | `CHARGER_*`/`BATTERY_*` estranhos off; gauge `BQ27XXX=m` + `BQ27XXX_I2C=m` (fragmento charger-battery) |
| CPUfreq sem provider | `CPUFREQ_DT=y`, `ARM_MEDIATEK_CPUFREQ=y`, `ARM_SCMI/SCPI_CPUFREQ=y`, `ACPI_CPPC_CPUFREQ=m`, sem tabela OPP no DTS; `GOV_USERSPACE=y`, sem `SCHEDUTIL` | providers off (+`CPUFREQ_DT_PLATDEV` off), `GOV_SCHEDUTIL=y`; `ARM_MEDIATEK_CPUFREQ_HW` segue só no fragmento opp (`=m`, símbolo local) |
| Remoteproc/pstore | `REMOTEPROC=y`, `REMOTEPROC_CDEV=y` (cdev userspace!), `MTK_SCP=m`, `RPMSG_CHAR/CTRL`, `PSTORE_CONSOLE/PMSG/RAM=y` sem `PSTORE` explícito — contra apu/scp-sensorhub/ramoops | todos off, `PSTORE` explícito off |
| BT/wifi connsys | `BT=m` + 14 `BT_*`, `CFG80211=m`, `MAC80211=m` — contra connsys (combo não portado, DTS disabled) | todos off |
| Power userspace | `POWERCAP=y`, `IDLE_INJECT=y`, `DTPM{,_CPU,_DEVFREQ}=y`, `PM_USERSPACE_AUTOSLEEP=y`, `PM_WAKELOCKS=y`, `HIBERNATION=y`, `DEVFREQ_GOV_USERSPACE=y`, `ARM_MEDIATEK_CCI_DEVFREQ=m` | todos off; órfãos `PM_WAKELOCKS_LIMIT/GC` removidos |
| PMIC/voltage | `MTK_SVS=m` (smart voltage scaling!), `MTK_PMIC_WRAP=y`, `SPMI{,_MTK_PMIF}`, `KEYBOARD_MTK_PMIC=m`, `TYPEC_MT6360=m`, `RTC_DRV_MT6397=y`, SCMI/SCPI protocol+clk | todos off |
| Reguladores/MFD | 33 `REGULATOR_*` + 19 `MFD_*` de PMICs estrangeiros `=y/=m` (MT6357/58/59/6360/6397 incl.) | família inteira off (core promptless fica) |
| Reset/watchdog | `POWER_RESET_*` (5), `SYSCON/NVMEM_REBOOT_MODE`, 6 watchdogs estrangeiros | off; ficam `WATCHDOG=y` + `MEDIATEK_WATCHDOG=y` |
| CMA | `CMA_DEBUGFS/AREAS/SIZE` + `DMABUF_HEAPS_CMA=m`, `CMA` ausente (default escondido) — contra reserved-memory | `CMA/DMA_CMA` explícito off, params órfãos removidos |
| IP errado/legado | `USB_DWC3/DWC2=y` (rodin é MTU3), `TOUCHSCREEN_GOODIX=y` (legado I2C, storm) | off; `GOODIX_BERLIN_SPI=m` fica |
| Userspace device access | `I2C_CHARDEV=y`, `SPI_SPIDEV=m`, `UIO/VFIO/VFIO_PCI=y` (escrevem em charger/PMIC via barramento) | off |

Total: **144 símbolos `=y/=m` → `is not set`**, 4 params órfãos
removidos, 5 linhas novas (`SCHEDUTIL`, gauge `_I2C`,
`CPUFREQ_DT_PLATDEV`/`PSTORE`/`CMA`+`DMA_CMA` off). Resultado:
1484 linhas, 688 `=y` + 490 `=m` + 261 `is not set`.

Conflito inter-fragmento (único): `rodin-73-pcie.config` (`PCI=n`)
× `rodin-73-pcie-host.config` (`PCI=y`+`GEN3=m`) — merge order
decidia. Fragmento pcie corrigido para concordar com o host
(skeleton 0125 fail-closed, DTS disabled); fundir um/outro/ambos dá
o mesmo.

Divergências fragmento×defconfig que **restam como WARN** (não-power,
donas são outras lanes, checker imprime, não mascara): `MEDIA_SUPPORT`
(camera), `IIO` (scp-sensorhub), `I2C/SPI_MT65XX`, `USB_MTU3/XHCI`,
`PHY_MTK_TPHY/XSPHY`, `TYPEC` — infra `=y` no defconfig vs `=m`/off
nos fragmentos. Ausências tipo `POWER_SUPPLY/PM/I2C/USB/PINCTRL`
no defconfig são promptless/default do savedefconfig, não "off" —
checker não as trata como desligadas.

## Arquivos (path-final)

- `arch/arm64/configs/rodin_defconfig` — corrigido (seed, ver blocker)
- `arch/arm64/configs/rodin-73-power-failclosed.config` — espelho do
  purge como fragmento fundível por último sobre base não-purgada
- `arch/arm64/configs/rodin-73-pcie.config` — conflito PCI resolvido
- `scripts/check-rodin-defconfig-power.py` — checker fail-closed:
  hard-off explícito exigido, famílias `CHARGER_/REGULATOR_/MFD_/BT_/
  POWER_RESET_/THERMAL_GOV_/PSTORE_/REMOTEPROC_` reprovam qualquer
  membro novo `=y/=m`, watchdog estrangeiro, gauge sem par `_I2C`,
  órfão sob pai off, símbolo local `=y`, duplicado/malformado/
  `false`/vazio, fragmento que ressuscita ou discorda de outro.
  **Sem allowlist/flag de prova**: com HW=0, flip exige editar
  checker+defconfig juntos, à vista.
- `tests/test_rodin_defconfig_power.py` — 12 testes, negativos por
  categoria/mutação
- `patches/0001-rodin-defconfig-power-purge-fail-closed.patch` —
  diff real (5 arquivos, +710/−152)

## Provas (timeout 60, só esta lane)

- checker no staging: `PASS (1456 símbolos, 0 warn)` rc=0; com
  fragmentos do staging: PASS rc=0
- checker no defconfig **original**: FAIL rc=1, **164 erros**
- checker corrigido + fragmentos **originais**: FAIL rc=1, 1 erro
  (conflito PCI inter-fragmento) + 10 WARN — prova que a correção
  do pcie é necessária e suficiente nesse eixo
- fragmento power fundido (last-wins simulado) sobre o defconfig
  original: PASS rc=0
- unittest: **12/12 OK** (incl. conjunto completo de fragmentos
  originais + overlay corrigido via `RODIN_FRAGMENTS_SRC`)
- patch: `git apply --check` PASS em mini-árvore pristina; após
  apply, checker PASS e árvore == staging (diff -r limpo)
- `py_compile` checker+teste: PASS

## sha256

```
2a6652562c5e8abf9c5934dec0860ccaa76f3f72256312a57db1825401529fc9  arch/arm64/configs/rodin-73-pcie.config
b1fcf2ceccfb4abf4d95515c9cb75aad2a97b53bdda687d41feb1f1b34d7630d  arch/arm64/configs/rodin-73-power-failclosed.config
d0da9529b12d62a4b19f7ba79a5d99f5facda3e6ea04d44a29da5aa0903d279a  arch/arm64/configs/rodin_defconfig
3ecc735acb115e7db9a75d033748f65d77f7eddd5623cf76b99cecc05f9234d9  scripts/check-rodin-defconfig-power.py
ba065b556bfb57bc41cb5bfcefb8e03f50c9ca3d49387267f94ff79eb70e9323  tests/test_rodin_defconfig_power.py
b848e5860d729df03abbd78d9010a446dffccf23036f9535dbfb605b9e622991  patches/0001-rodin-defconfig-power-purge-fail-closed.patch
```
(STAGING.md fora da própria lista.)

## Blockers honestos

1. **Regen obrigatória antes de consolidar**: defconfig corrigido é
   seed, não savedefconfig canônico. Rodar `olddefconfig`→
   `savedefconfig` na árvore 7.3 pinada (local build machine) e conferir o
   `.config` resolvido: explícitos `is not set` de default-n serão
   omitidos pelo savedefconfig (ok se o resolvido mantém off —
   checker deve rodar também sobre o `.config` resolvido, onde
   ausência de hard-off precisa virar exceção revisada, não relaxo
   silencioso), e dependentes de reguladores/MFD/SCMI purgados podem
   cair em silêncio (áudio MT6358/59, etc.) — auditar o diff do
   resolvido, não só o seed. Sem árvore pinada nesta VM, não provei
   round-trip nem build.
2. Purge de família (regulador/MFD) é decisão HW=0: quando o PMIC
   real (MT6375?) for provado, a lane dele reabre símbolo+checker
   juntos. Idem charger BQ25985 (não existe upstream).
3. Residuais fora do escopo power, não tocados: `KEXEC/KEXEC_FILE=y`,
   sensores thermal `=m`, WARNs de infra acima, 908→módulos herdados.
4. Nada aqui move placar/HW: continua NAO-FLASHABLE, HW=0.
