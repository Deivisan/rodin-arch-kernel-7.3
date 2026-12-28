# STAGING orch4 gauge-chargepump — NAO-FLASHABLE, HW=0, authorizes=false

Base auditada (leitura, não editada, git status limpo): orch4-power @ e2325e3.
Vendor (leitura ssh-tailnet local build machine): fonte-interna-nao-publica @ a4e7c317.
Sem push/merge/flash/reboot/UFS/DL0/carga. Zero escrita/atuação: checker e
testes só leem texto; mutações de teste só em tempdir.

## Arquivos (sha256)
- AUDIT.md `276b9a4980e9a5538cd8e9304bf71e05f6d03bb0608079beba71a7c3dce42894`
- checker.py `6b820b4fb3376b9440825563ea95c16f4e38fccfbfa2c6d393286590ae9e1647`
- driver-data.json `e7793e33fddeb196f677a6488f20efd6bf4a6b5648ce376a241fbdce0f348e8c`
- test_gauge_chargepump.py `9c67dd6ae800169cdfe5db2a3d7dd1404347ffcf186ef148d2d15e9702dca651`
- fixtures/pass-charger.dtsi `d80749430ebdf9363a0c2fdffb5f52be954e69ca2df77c466b6ce17c25c575d7`
- fixtures/pass-defconfig `d338db818968dc4000ee065d44476d997c94d977d6db9e259d97d3c069b2b1d6`
- fixtures/pass-i2c.dtsi `0a2f773ac3722eec8c9b555cc89fbb3925809aeea003bc9a3fb58faf90d0a07f`
- fixtures/pass.config `ca3c2831fb4a1c909d4b0242472493d67dbb318ab979be51630fcab05b70da4e`
- STAGING.md (este arquivo; hash fora dele mesmo)

Paths: ~/workspace/kernel/orch73/orch4-staging/gauge-chargepump/{AUDIT.md,
checker.py,driver-data.json,test_gauge_chargepump.py,STAGING.md,fixtures/}

## Provas (timeout 60)
- `python3 -B -m unittest test_gauge_chargepump` → 19 tests OK.
- checker nas fixtures limpas → PASS rc=0 (PASS nunca autoriza enable).
- checker na worktree real → FAIL rc=1, 3 violações de defconfig:
  CONFIG_CHARGER_BQ25980=y (atuante-capaz, família BQ25985 sem prova de
  of_match), CONFIG_BATTERY_BQ27XXX=y vs fragmento =m, defconfig sem
  CONFIG_BATTERY_BQ27XXX_I2C. DTS/buses/fragmento: conformes, disabled.

## Próximo passo proposto (não aplicado, aguarda orquestrador)
Remover/rebaixar CONFIG_CHARGER_BQ25980 no rodin_defconfig e alinhar
BQ27XXX=m+_I2C=m; re-rodar checker até PASS. Enable de nó/bus continua
proibido sem HW validado + build local build machine + OK explícito do Deivison.
