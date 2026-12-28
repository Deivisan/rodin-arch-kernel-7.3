# Lane 26 — recibo de build (integrado em f043fc2, NAO-FLASHABLE)

O fix provado aqui (lane21 + emenda LVTS) foi integrado na main
`f043fc26a842f078d5c65e6bef7a1ed45d8664a6` (lote 13/16/19/21/23/24/25). Este arquivo e o recibo:
build/QEMU PASS na arvore 033dbd7+fix, HW=0, sem flash/reboot/UFS.
Nao e prova de build do HEAD f043fc2 inteiro nem de hardware.

---

# Lane 26 — build main pós-fix defconfig órfãos (NAO-FLASHABLE, HW=0)

2026-12-26 05:52–06:08 -03, local build machine, sem push/flash/reboot/UFS.
Base: main `033dbd7edde751f859f78e81b0baade08a707764` (ls-remote início
e fim iguais; fix lane21 NÃO estava na main) + patch lane21 aplicado
em worktree isolada (`/tmp/metodologia-lanes-26-build-fix/repo`) +
emenda lane26 LVTS (abaixo). Árvore pinada `5e357b17` (v7.3.11)
reciclada do scratch lane17 SSD, clang/LLD 23.1.7, `-j12`, `nice -n 10`,
espera de mini-build alheio + flock nos 2 locks (canônico + 73).

## Resultado: PASS

- `BUILD_RC=0` (`MINI_BUILD_OK`, `DEFCONFIG_FAILS=0`),
  `INITRAMFS_RC=0`, `QEMU_RC=0`.
- Unittests focados 27 OK (skipped=1); checkers power PASS (1419
  símbolos, 0 warn), roundtrip PASS (1467 linhas, y/m/n 638/404/361,
  findings == DEBT 100), cpufreq-cooling PASS.
- QEMU `--virt` + initramfs: `QEMU_SMOKE_OK`, Linux 7.3.11-rodin,
  `Run /init` 0,621 s, `RODIN_INITRAMFS_OK`, power down 0,663 s.
  Prova Image+userspace na virt; não prova DTB rodin nem HW.

## Artefatos (local build machine `/dev/shm/metodologia-lanes-26-build-fix/artifacts/`)

- `Image` 34.175.488 B sha256
  `7bcc9ad34c4ff19c0a920f93a2eb159971920553d40b48d45f67d10d2a734a82`
- `mt6899-rodin.dtb` 54.733 B, 1 status okay, sha256
  `035cc7f26f91bafa954203528303dd0bfaa5a13a60a3f176227f4274476a1fe7`
- `initramfs-min.cpio.gz` 257.649 B sha256
  `1e32937054170fcd0c93f959eb86b2a83ceaa3b17b9ff02e62ac8d7b96301e1d`
  (idêntico lane15)
- `System.map` 5.535.883 B sha256
  `c7906b339d5b1501b5af50f35d783267730f8778f81cecfb37a0345b6a59fe30`
- `mini-build.log` 78.133 B sha256 `b4fecd36…b16dd3b`;
  `qemu-virt.log` 27.538 B sha256 `fde5fa87…607b54a`
- Patch final completo (lane21+emenda, 8 arquivos) 16.375 B sha256
  `a7557e9b4f6ea900a325396f8077247ffe426295caa40125ad905d0504f0956a`,
  cópia persistente SSD
  `/mnt/ssd/arquivo/rodin-forja/muse-builds/metodologia-lanes-17-build-head/lane26-build-fix.patch`
  (+ `lane26-RESULT.txt`/`lane26-mini-build.log`/`lane26-qemu-virt.log`).
  Não veio p/ staging local: escrita de conteúdo CONFIG_* bloqueada
  nesta VM (Operation not permitted).

## Achados / emenda lane26

1. Patch lane21 não aplica via `git apply` estrito (hunk1 sem contexto,
   `rodin_defconfig:1`); `patch -p1` aplica (hunk4 fuzz 2 nos 2
   configs). Resultado conferido: 1467 linhas, unittests OK.
2. **Fix lane21 incompleto**: restou `MTK_LVTS_THERMAL=m` órfão —
   pai real é `MTK_THERMAL` (`if MTK_THERMAL` em
   `drivers/thermal/mediatek/Kconfig`), não `THERMAL=y`. Mini-build
   v2 reprovou só nele (5 s). Emenda fail-closed (`emenda-lvts.py`
   neste staging): LVTS off explícito em defconfig/seed/fragmento
   cpufreq-cooling, sem religar `MTK_THERMAL`; checker power
   HARD_OFF += `MTK_THERMAL`/`MTK_LVTS_THERMAL`, REQUIRED sem LVTS,
   ORPHAN_EXACT pai corrigido; checker cooling LVTS
   REQUIRED→FORBIDDEN_ON (parser não lê off como `n`); teste lane21
   e stats roundtrip (m 405→404, n 360→361) atualizados.
   Integrar = usar o patch final lane26, não o da lane21 sozinho.

## Armazenamento (trocou destino, seguiu)

NVMe metadata btrfs esgotada (clone e out ENOSPC em 1 s, depois nem
arquivo de 3,5 KB), SSD 100% (250–320 M livres), quota /tmp estourou
aos 212 s de build (out parcial 404 M). Out movido p/ `/dev/shm`
(16 G livres) e retomada incremental 126 s até `MINI_BUILD_OK`+QEMU.
Compilação cheia = v2 (212 s) + retomada; não é build limpo de 126 s.
Nenhum scratch alheio apagado.

Scripts: `remote-prep.sh`, `emenda-lvts.py`, `remote-build.sh` neste
staging. Logs/RESULT na maquina de build local em
`/dev/shm/metodologia-lanes-26-build-fix/` (volátil) + cópias SSD acima.
