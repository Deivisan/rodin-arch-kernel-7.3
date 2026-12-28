# rodin suspend compile-only (delta noite-0621/06)

NAO-FLASHABLE, HW=0, sem flip. O esqueleto fail-closed
`drivers/misc/mediatek/suspend/mt6899-suspend-rodin.c` ja existe no
staging noite-0435/02-suspend (probe/enter `-EOPNOTSUPP`, ops nunca
registradas, configs off, idle-states disabled) -- esta lane NAO o
recria. O delta e so a prova compile-only que faltava la (sem
build): stubs minimos em `include/linux/` + checker que compila o
esqueleto com o compilador host (`-pipe -c -o /dev/null` +
`-pipe -S -o -`, sem link, sem executar, sem temp, sem
local build machine/Modal/PC).

`scripts/check-rodin-suspend-compile-only.py` exige: compila com
`-Wall -Wextra -Werror`, simbolos externos subset de {dev_err,
platform_driver_register, platform_driver_unregister}, nenhum
simbolo de atuacao (suspend_set_ops/cpuidle/psci/cpu_suspend),
`-95` materializado, strings do compatible e da recusa presentes,
pins de fonte do fail-closed. Os stubs nao declaram
`suspend_set_ops`, entao referencia-lo nem compila. Mutantes em
`tests/test_rodin_suspend_compile_only.py` (8, via stdin).
Isto NAO e suspend/cpuidle funcionando nem build de kernel:
e compile-only de um objeto que recusa bind.
