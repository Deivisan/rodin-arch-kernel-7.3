# STAGING — charger MT6375 (Orquestrador 4/5, Linux 7.3 rodin)

NAO-FLASHABLE, HW=0, tudo disabled. Sem push, sem merge, worktree
intacta. Zero flash/reboot/UFS/DL0/carga.

## Auditoria (somente leitura, worktree orch4-power @ e2325e3, limpa)

- DTS já existe e está correto fail-closed:
  `arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi` —
  `mt6375: pmic@34` (`mediatek,mt6375`, `reg=<0x34>`) em `&i2c5`,
  filhos `mt6375_chg` (`mediatek,mt6375-chg`) e `mt6375_gauge`
  (`mediatek,mt6375-gauge`), todos `status="disabled"`, sem
  interrupts/pinctrl/supplies/reguladores/nós de algoritmo
  (`mediatek,charger`/`pd_cp_manager`/`lk_charger` omitidos).
- Triplo-disabled confirmado: `i2c5` (`i2c@11f01000`) disabled em
  `mt6899-i2c-spi.dtsi`; fragmento disabled; `mt6899-rodin.dts`
  re-asserta `&mt6375`/`&mt6375_chg`/`&mt6375_gauge` disabled.
- Config: `rodin-73-charger-battery.config` só liga
  `POWER_SUPPLY` + `BATTERY_BQ27XXX(_I2C)=m` (gauge read-only);
  nenhum driver MT6375. `rodin_defconfig` tem outros chargers
  (`CHARGER_MT6360=m`, `BQ25890=m`, `BQ25980=y`, `RK817=m`) —
  nenhum casa `mediatek,mt6375*`; pré-existente, não tocado
  (BQ25980=y é família charge-pump, nó segue disabled).
- Driver MT6375: **inexistente** em `drivers/`+`include/`
  (grep estreito, 0 hits). Filho TCPC também não é descrito no
  DTS (só chg+gauge) — mantido assim, sem inventar nó.
- Conclusão: não havia o que corrigir no DTS/config; faltava o
  esqueleto/driver-data que reivindica o compatible com recusa
  explícita, em vez de deixar cair em módulo vendor.

## Entrega (staging próprio, espelha árvore real)

| Path | Papel |
|---|---|
| `drivers/power/supply/charger-mt6375.h` | driver-data: compatible filho, addr pai 0x34 (só registro anti-drift), `hw_validated=false`, `actuation_allowed=false`, guard incondicional `-ENODEV` |
| `drivers/power/supply/charger-mt6375.c` | platform driver só do filho `mediatek,mt6375-chg` (não reivindica pai MFD/gauge/TCPC); probe loga e recusa `-ENODEV`; zero barramento/registrador/power_supply/regulador/GPIO/IRQ |
| `drivers/power/supply/Kconfig.mt6375` | `CHARGER_MT6375` tristate, `depends on POWER_SUPPLY`, sem default (off) |
| `drivers/power/supply/Makefile.mt6375` | `obj-$(CONFIG_CHARGER_MT6375) += charger-mt6375.o` |
| `arch/arm64/configs/rodin-73-charger-mt6375.config` | `# CONFIG_CHARGER_MT6375 is not set` explícito |
| `Documentation/devicetree/bindings/power/supply/mediatek,mt6375-chg.yaml` | binding mínimo, `additionalProperties: false` (propriedade vendor não entra silenciosa) |
| `tests/check_charger_mt6375.py` | checker fail-closed: DTS/config da worktree + código (comentários removidos) |
| `tests/host_test.c` | prova host do guard (dados reais, NULL e gates virados → `-ENODEV`) |
| `tests/test_charger_mt6375.py` | 12 testes, incl. mutações negativas |

Decisão de camada: filho platform, não I2C do pai — o pai é MFD
(chg/gauge/TCPC); reivindicar `mediatek,mt6375` num driver de
charger bloquearia as outras funções. Sem MFD, o filho nunca é
instanciado; com MFD futuro, probe recusa. Virar boolean não
habilita nada: guard recusa também após os gates (sem mapa de
registradores provado, não há driver).

## Provas (timeout 60)

```
$ python3 -B tests/check_charger_mt6375.py
PASS charger-mt6375 fail-closed: DTS triplo-disabled, probe -ENODEV, zero atuacao, config off
$ python3 -B -m unittest tests/test_charger_mt6375.py
Ran 12 tests in 0.171s  OK
```

Mutações rejeitadas: escrita de registrador, registro de
power_supply, probe retornando 0, virar `hw_validated`/
`actuation_allowed`, reivindicar compatible do pai, remover a
recusa incondicional, Kconfig `default y`, config `=y`, DTS
`status="okay"`. Host test compila `cc -std=c11 -Wall -Wextra
-Werror` e passa. YAML parseia. Linhas C ≤80 colunas.
Worktree: `git status` limpo, HEAD `e2325e3` (não editada).

Não provado: compilação do objeto contra árvore kernel real.
Sonda estreita read-only na maquina de build local (`muse-builds/73-*`) não
localizou árvore kernel completa pronta; não varri além disso.
Passo de integração: colar fragmentos Kconfig/Makefile na
árvore real, `make -j2` (nice 10, local build machine) só
`drivers/power/supply/charger-mt6375.o` com
`CONFIG_CHARGER_MT6375=m` em build descartável — config de
produção segue not-set e DTS segue disabled.

## Gates para um dia sair do fail-closed

MFD MT6375 real + mapa de registradores provado da fonte vendor
+ leitura I2C validada em HW no rodin + OK explícito do
Deivison. Até lá: nenhum número de corrente/CV/terminação/OTG/PD
é afirmado neste staging.

## sha256

```
69c104b958c6ba291ef1833ed537df2430c56872fb88406e63d11858a910efe7  Documentation/devicetree/bindings/power/supply/mediatek,mt6375-chg.yaml
3ae7c8024fbc01f203d79fd1a0bc52b87ab1fb901aff120709275e40823f3007  arch/arm64/configs/rodin-73-charger-mt6375.config
cee2e244d426fad54f5d179c2fadf83008225cbfedfaf7452c18d354458a31fe  drivers/power/supply/Kconfig.mt6375
d14632c3883ec7d087290fe9414bb44dabfd5582b21e0431f1952dce343fed06  drivers/power/supply/Makefile.mt6375
55223093ffbdd3fd22172f5344aba00bb85be747840ea7feff15c16b1e52f684  drivers/power/supply/charger-mt6375.c
87ed06f181873ec4eafbd137391e61190c5a5f3b04aa976ac55e17cdee856419  drivers/power/supply/charger-mt6375.h
6199b632e6569d00a62de0f3c0c2eed060408dda1b86f13318b90d203922f62c  tests/check_charger_mt6375.py
5bee5d27e1840460791c32121bb690186b0d7e26bfc4d0df3f90f0a79bf4c6c9  tests/host_test.c
c2ad53821fb0318d670e5fe932f498dd507a9331873cea2dc3c8c60c3defeaf0  tests/test_charger_mt6375.py
```

(STAGING.md fora da própria tabela.)

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
