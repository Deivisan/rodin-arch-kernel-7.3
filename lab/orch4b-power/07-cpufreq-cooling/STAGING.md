# STAGING — lane power 7/8 cpufreq-cooling (orch4b, kernel 7.3 rodin)

NAO-FLASHABLE · HW=0 · base worktree somente-leitura
`~/workspace/kernel/orch73/orch4-power2` @ cce2bc1 (limpa ao fim).
Sem push/branch remota/merge/flash/reboot/UFS/DL0. Nada aplicado à
worktree; integração = copiar `path-final/` p/ paths homônimos,
merge_config.sh do fragmento sobre rodin_defconfig + olddefconfig
na árvore pinada (conferir round-trip), rodar checker+teste.

## Arquivos (sha256)

```
f1251188b911b4a9bf83c5390e0b9b2d678c252681d01e97becbeab18078b9bc  RECONCILIACAO.md
55a97e69db8fb27d1d8892265d46a9f32b2191bf7a08f546b38b33b031a4546c  path-final/arch/arm64/configs/rodin-73-cpufreq-cooling.config
3450aa9d1cf2263bee4d53412da77c58fd163ecb4fb5e38127d2131e26574278  path-final/scripts/check-rodin-cpufreq-cooling.py
30562316beb422753cb91f069f7f43b3b5a4af2b80ce896aa5f7193c74c0ee28  tests/test_cpufreq_cooling.py
```

## Provas (reproduzir)

```
WT=~/workspace/kernel/orch73/orch4-power2
L=~/workspace/kernel/orch73/orch4b-lanes/07-cpufreq-cooling
python3 $L/path-final/scripts/check-rodin-cpufreq-cooling.py $WT \
  --fragment $L/path-final/arch/arm64/configs/rodin-73-cpufreq-cooling.config \
  --defconfig $WT/arch/arm64/configs/rodin_defconfig   # PASS + 30 INFO
python3 $L/path-final/scripts/check-rodin-cpufreq-cooling.py $WT \
  --raw-defconfig $WT/arch/arm64/configs/rodin_defconfig  # FAIL rc=1, 29 violações
cd $L && timeout 60 python3 -m unittest discover -s tests -v  # 19/19 OK
```

Resumo/gaps: `RECONCILIACAO.md`. Contrato: zero OPP inventada,
zero cooling sem cooling-device provado (`PROVEN_COOLERS={}`),
cooling-registering OFF (nem =m), cpufreq-hw=m + nós disabled.
