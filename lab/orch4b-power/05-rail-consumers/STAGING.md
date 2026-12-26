# Lane power 5/8 — consumidores dos 23 rails MT6368 (orch4b, kernel 7.3 rodin)

Base: worktree somente leitura `orch4-power2` main `cce2bc1` (status limpo
antes/depois). NAO-FLASHABLE, HW=0. Sem push/branch/merge/flash/reboot/UFS/DL0.

## Achado central (medido, comentários removidos)

- 23 rails definidos em `mt6899.dtsi` (`second-pmic@5`, disabled).
- Consumidores reais `*-supply = <&mt6368_*>`: **0/23**.
- Só 2 rails têm referência fora da definição — overrides de board
  `&mt6368_vio28` (1,8 V) e `&mt6368_vibr` (3,0 V) em `mt6899-rodin.dts`,
  que são constraint, não consumidor. **21 sem sequer referência.**
- `regulator-always-on`/`boot-on` em código: 0 (vendor VUSB/VANT18 e
  SX9373/VRF18_AIF deliberadamente não copiados). Labels pendurados: 0.
- Risco hoje zero (sem driver, `&spmi`/`&mt6368` disabled, core não
  registra rail); no flip com full constraints o regulator core
  desabilitaria em late_initcall os 23 rails sem consumidor que o
  bootloader deixou ligados — detalhe no mapa.

## path-final (3 arquivos, nenhuma mudança em DTS)

| arquivo | sha256 |
|---|---|
| path-final/docs/power/mt6368-rail-consumers.md | e4044e93572762f9b60253c94d96312671d8f59efbeb5a6f06bce9c69e0a2fd5 |
| path-final/scripts/check-rodin-mt6368-rail-consumers.py | 3db785632d4f8b600e44e5cca3900f23893667eded2dedcb458d5e896a8d12b0 |
| path-final/tests/test_check_rodin_mt6368_rail_consumers.py | f75cb0d6605577e9074e0b41fc129dc6178dc6f39c05de4719f7d35942894976 |

Mapa: decisão registrada p/ os 23 (keep-disabled=12, future-consumer=6,
board-constraint-only=2, vendor-always-on-dropped=3), evidência citada
por rail, `sem-evidencia-na-arvore` onde não há (não inventado dono de
buck/vcn33/vefuse). Nenhum label inexistente referenciado (mt6363_*
citados pelas lanes apu/storage seguem só em comentário, fora daqui).

Checker fail-closed: conjunto exato de 23 rails; label pendurado reprova;
always-on/boot-on sem linha `always-on-proof:` + consumidor real reprova;
rail sem consumidor e sem decisão registrada reprova; `&spmi`/`&mt6368`
precisam seguir disabled.

## Provas

- Checker contra a árvore atual (sem o mapa): rc=1,
  `rails=23 consumers=0 no-consumer=23 always-on=0 decisions=0` + 23 FAIL
  de decisão ausente — fail-closed demonstrado no estado real.
- Teste (timeout 60): `RODIN_TREE=orch4-power2 python3
  path-final/tests/test_check_rodin_mt6368_rail_consumers.py -v` →
  **8/8 OK em 1,4 s** (1 positivo árvore real+mapa, 6 negativos:
  always-on, boot-on, sem decisão, label pendurado, 24º rail, mt6368
  okay; 1 comentário ignorado).
