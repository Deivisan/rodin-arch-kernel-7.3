# STAGING — charger MT6375 compile lane 06 (orch4b, Linux 7.3 rodin)

NAO-FLASHABLE, HW=0, tudo disabled, zero atuação de carga.
Sem push/branch remota/merge/flash/reboot/UFS/DL0. Worktree local
`orch4-power2` @ `cce2bc1` somente leitura, intacta (status limpo).
Base: `lab/orch4-power/charger-mt6375/` integrada; este staging
corrige bugs reais dela e prova compilação do objeto. Paths
espelham a árvore real (path-final).

## Bugs reais corrigidos (4 arquivos; resto idêntico à base)

1. **Checker quebrado pós-integração** (`tests/check_charger_mt6375.py`):
   `WORKTREE = STAGING.parent.parent/"orch4-power"` apontava para
   `lab/orch4-power/` — checker rc=1 e testes DTS falhavam no
   layout integrado. Agora: `$RODIN_WORKTREE`, senão ancestral que
   contém o fragmento DTS, senão irmão `orch4-power2`/`orch4-power`.
2. **Guard com gate invertido** (`charger-mt6375.h`):
   `data->actuation_allowed` recusava quando a atuação estava
   permitida e deixava passar (para a recusa incondicional) com
   `hw_validated=true, actuation_allowed=false`. Semântica agora
   `!data->actuation_allowed`; recusa incondicional mantida.
3. **Checker contornável**:
   - probe só conferia presença do guard e `return 0;` literal —
     `return (0);`, ternário ou retorno direto passavam. Agora o
     `.c` deve ter exatamente `return mt6375_charger_probe_guard(data);`
     e o header exatamente dois `return -ENODEV;`.
   - strip de comentários ingênuo: `"/*"` em string escondia código
     e `"//"` truncava a linha. Agora scanner ciente de literais.
   - tokens proibidos não pegavam `devm_regulator_get(` etc.
     (`\b` não dispara após `devm_`). Agora regex de chamada por
     família (regmap/i2c/power_supply/regulator/gpiod/gpio/irq/
     property_read/work/pm_runtime), sem falso positivo em
     `parent_i2c_addr`.
   - DTS: "todo status presente é disabled" aceitava nó **sem**
     status (default DT = enabled). Agora cada nó
     `mt6375`/`mt6375_chg`/`mt6375_gauge` deve declarar disabled
     no próprio bloco (brace-counted; pai antes do 1º filho).
   - propriedades: `vin-supply`, `*-gpios`, `pinctrl-N` escapavam;
     agora cobertas. Kconfig: `def_bool/def_tristate` e
     `select/imply CHARGER_MT6375` escapavam; agora rejeitados.
4. **Host test vacuoso sob `-DNDEBUG`** (`tests/host_test.c`):
   `assert()` some com NDEBUG. Agora checks explícitos com
   retorno 1, incluindo cada gate virado sozinho.

Não-bug verificado: `of_device_get_match_data` está declarado em
`<linux/of.h>` na árvore 7.3.11 (linhas 380/980) — include atual
basta, compilação abaixo confirma.

## Provas

```
$ python3 -B tests/check_charger_mt6375.py        # rc=0
PASS charger-mt6375 fail-closed: DTS triplo-disabled, probe -ENODEV, zero atuacao, config off
$ RODIN_WORKTREE=.../orch4-power2 python3 -B tests/check_charger_mt6375.py  # rc=0
$ python3 -B -m unittest tests/test_charger_mt6375.py
Ran 17 tests in 0.936s  OK
```
17 testes (12 originais + 5 novos: return variants, devm/string-hidden,
DTS sem status + vin-supply, def_bool, host sob -DNDEBUG).
Linhas C ≤80 colunas.

### Compilação objeto na maquina de build local (1 build leve, restaurado)

Árvore real Linux 7.3.11 (`73-defconfig-full/tree` @ `14c97f2db`),
worktree isolada descartável em `/tmp` (detached), fragmentos
Kconfig/Makefile anexados só nela, `.config` copiado do out
existente + `CONFIG_CHARGER_MT6375=m` (só no build descartável;
fragmento de produção segue not-set, DTS segue disabled):

```
olddefconfig_rc=0  CONFIG_POWER_SUPPLY=y  CONFIG_CHARGER_MT6375=m
nice -n 10 make -j2 ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- W=1 \
  drivers/power/supply/charger-mt6375.o
build_rc=0   CC [M] drivers/power/supply/charger-mt6375.o  (4952 bytes)
undefined: __platform_driver_register, __this_module, _dev_err,
  of_device_get_match_data, platform_driver_unregister
```
Zero símbolo de regmap/i2c/power_supply/regulator/GPIO/IRQ no
objeto. Worktree e out removidos; árvore principal
`git status --porcelain` vazio após o build.

## Gaps honestos

- Objeto compila, mas módulo não foi linkado (`.ko`), nem
  `dt_binding_check` rodado no YAML, nem checkpatch.pl executado.
- HW=0: nenhum mapa de registradores, MFD pai inexistente, filho
  nunca instanciado; probe recusaria `-ENODEV` se fosse.
- Gates para sair do fail-closed inalterados: MFD MT6375 real +
  registradores provados da fonte vendor + leitura I2C validada
  em HW + OK explícito do Deivison.

## sha256

```
69c104b958c6ba291ef1833ed537df2430c56872fb88406e63d11858a910efe7  Documentation/devicetree/bindings/power/supply/mediatek,mt6375-chg.yaml
3ae7c8024fbc01f203d79fd1a0bc52b87ab1fb901aff120709275e40823f3007  arch/arm64/configs/rodin-73-charger-mt6375.config
cee2e244d426fad54f5d179c2fadf83008225cbfedfaf7452c18d354458a31fe  drivers/power/supply/Kconfig.mt6375
d14632c3883ec7d087290fe9414bb44dabfd5582b21e0431f1952dce343fed06  drivers/power/supply/Makefile.mt6375
55223093ffbdd3fd22172f5344aba00bb85be747840ea7feff15c16b1e52f684  drivers/power/supply/charger-mt6375.c
e573d061f3c58c988c488d12b5a972558793ddbff03ce2b0440a5e6499bf6903  drivers/power/supply/charger-mt6375.h
413305203ecb79af54d1c7513543a7cbf485026b0f855ab68d84176d2981bd67  tests/check_charger_mt6375.py
a1882112bb9d77895b21c370a82bc862989d544af61b7d32eab5bf8ade9e2771  tests/host_test.c
dbb97fa8f64e9089cd2af3f8e11525f932e9d99ecc2a6dde4cbcfb08ed1467ab  tests/test_charger_mt6375.py
```

(STAGING.md fora da própria tabela.)

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
