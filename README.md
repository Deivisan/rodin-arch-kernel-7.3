<p align="center">
  <img src="docs/assets/banner-rodin-73.webp" alt="rodin-arch-kernel-7.3 — Linux 7.3 · Arch Linux ARM · POCO X7 Pro" width="100%">
</p>

<h1 align="center">rodin-arch-kernel-7.3</h1>

<p align="center">
  <b>Linux 7.3 mainline-style para Arch Linux ARM no POCO X7 Pro</b><br>
  codename <code>rodin</code> · SoC MediaTek <code>MT6899</code> · aarch64
</p>

<p align="center">
  <img alt="status" src="https://img.shields.io/badge/status-NAO--FLASHABLE-red?style=for-the-badge">
  <img alt="kernel" src="https://img.shields.io/badge/kernel-Linux%207.3.11-00ff88?style=for-the-badge&logo=linux&logoColor=black">
  <img alt="arch" src="https://img.shields.io/badge/Arch%20Linux-ARM-36e0ff?style=for-the-badge&logo=archlinux&logoColor=black">
  <img alt="placar" src="https://img.shields.io/badge/offline-28%2C42%25-a06bff?style=for-the-badge">
  <img alt="hw" src="https://img.shields.io/badge/hardware-0%2F190-orange?style=for-the-badge">
  <img alt="ci" src="https://img.shields.io/badge/CI-mini--build%20EM%20ANDAMENTO-orange?style=for-the-badge">
</p>

> [!CAUTION]
> **NAO-FLASHABLE.** Este kernel **não** deve ser gravado no aparelho.
> Zero flash, zero reboot de teste, zero escrita em UFS/GPT/partições e zero
> playback DL0/FS19xx até os gates G0–G5 fecharem **e** houver OK explícito
> do Deivison nomeando a ação. Tudo que toca hardware nasce `disabled` e
> fail-closed: sem provider provado, não liga.

---

## 📊 Status atual — 26/12/2026

```
🐧 Linux 7.3   ███░░░░░░░  28,42% offline  (54/190 células)
📱 Hardware    ░░░░░░░░░░   0,00%           (0/190 — nada provado no aparelho)
🚦 Gates       G0/G2/G4 PARTIAL · G1 FAIL · G3 STALE · G5 🔒 (0/6 PASS, lane 28)
🌿 Branches    só main — 59 branches swarm/* consolidadas e apagadas
📌 main HEAD   f043fc2 (metodologia lanes 13/16/19/21/23/24/25, fail-closed)
🟠 CI          mini-build EM ANDAMENTO no HEAD (run 51927585484: mini success, kernel-mini pendente)
```

**Por que a porcentagem não subiu (honesto):** o placar só move com prova
nova auditada célula a célula. A reauditoria lanes 20/25/27 decompôs
**43 das 54** células legadas com prova `rc=0` (11 seguem unattributed;
checker/test 42/42 fecham, 21/21 subsistemas), mas **não creditou célula
nova**: `54/190 = 28,42%` offline, **HW 0/190**. Quase tudo segue
`disabled` no DTB (exatamente 1 `okay`: o `uart0`).

| Prova | Resultado |
|---|---|
| Série de patches 0001–0128 | `git am` 0001–0126 limpo sobre Linux 7.3.11 pinado (`5e357b17`, lane 14); 0127 header pmdomain + 0128 registro integrados em `f043fc2`, quarentena vazia, `series`/`SHA256SUMS`=128 |
| Build defconfig-fix (lane 26) | PASS no deivihome sobre `033dbd7`+fix lane21/emenda LVTS: `BUILD_RC=0`/`MINI_BUILD_OK`, Image 34.175.488 B, DTB 54.733 B (1 `okay`), QEMU `virt`+initramfs `QEMU_SMOKE_OK`; recibo em `lab/metodologia-73/26-build-recibo/` — não é build da árvore `f043fc2` inteira |
| defconfig | 1.467 linhas, órfãos `=m` fechados fail-closed (LVTS off explícito, sem religar MTK_THERMAL/IIO/NVMEM), roundtrip DEBT 100, stats 1419 símbolos y/m/n 638/404/361 |
| CI `mini-build` | 🟠 **EM ANDAMENTO no HEAD** `f043fc2`: run [51927585484](https://github.com/Deivisan/rodin-arch-kernel-7.3/actions/runs/51927585484), job `mini` success, `kernel-mini` pendente na avaliação; nunca houve run verde completo do mini-build real fail-closed/clang-18 |
| Placar reauditoria (lanes 20/25/27) | 54/190 = 28,42% offline, HW 0/190; 43 decompostas + 11 unattributed, checker/test 42/42, sem crédito novo |
| Gates G0–G5 (lane 28) | 0/6 PASS sobre `f043fc2`: G0/G2/G4 PARTIAL, G1 FAIL, G3 STALE, G5 BLOCKED — FAIL-NAO-FLASHABLE |

**CI — histórico honesto:** o run anterior (`033dbd7`, 51920647052) foi
🔴 vermelho (parser LLD no `kernel-mini` + `/ulposc` no `mini`, lane 19).
As duas correções entraram em `f043fc2`; no run atual o `mini` já passou
e o `kernel-mini` estava pendente na avaliação — verde só se afirma com
run `success` completo no HEAD.

---

## 🧩 O que tem aqui

<p align="center">
  <img src="docs/assets/bringup-mt6899.webp" alt="MT6899 bring-up fail-closed: subsistemas disabled, uart0 okay" width="100%">
</p>

- **DTS real do MT6899/rodin** — `arch/arm64/boot/dts/mediatek/mt6899*.dtsi`:
  clocks, pinctrl/pinmux, IOMMU/SMI, USB (MTU3, não DWC3), display/painel,
  touch Goodix + FocalTech dual-source, GPU Mali, modem CCCI, connsys,
  câmera, áudio, thermal LVTS, charger/battery, NFC, fingerprint, PCIe,
  APU, SCP/sensorhub, ramoops — **tudo `disabled`**, valores vendor-verbatim.
- **Drivers esqueleto fail-closed** — clk/pinctrl MT6899, apmixedsys PLLs,
  scpsys/power-domain, cpufreq-hw, DSI/MIPI D-PHY, connsys, SCP, Goodix
  GT9916R com storm guard, FocalTech FT3683G, AW21024: validam o contrato
  e recusam probe (`-ENODEV`/`-EOPNOTSUPP`) até o provider existir.
- **Patches** — série `patches/rodin/0001–0128` com `series` + `SHA256SUMS`
  (quarentena vazia); 0113–0122 (enable) são **proposta**, fora do build padrão.
- **defconfig** — `arch/arm64/configs/rodin_defconfig` a partir do vendor,
  sem binder/KASAN/debug de Android; 82 símbolos vendor caídos auditados
  em `docs/real/73-defconfig-dropped-audit.md`, 1.467 linhas, órfãos
  fechados fail-closed (lane 21/26).
- **CI honesto** — `mini-build` (1–5 min, sem verde falso) e `qemu-smoke`
  fail-closed: sem script/prova, é FAIL, nunca PASS. No HEAD `f043fc2`
  o run estava em andamento, sem verde completo (ver Status).

## 🛠️ Metodologia

1. **Resolver local primeiro** — lanes em worktrees/stagings locais,
   5 orquestradores × até 10 subagentes, sem push por lane.
2. **Consolidar numa branch única** — revisar, testar, `dtc` PASS.
3. **Subir pra `main`** — que é a única branch remota. Nada de 59 branches.
4. **Fail-closed sempre** — teste negativo, checker sem IP/home/segredo,
   nó novo nasce `disabled`, flip só com provider + prova + OK.
5. **Placar só com prova** — compilação/QEMU offline não vira % sem
   reauditoria; hardware só conta medido no aparelho.

## 🚀 Build (offline, sem flash)

```bash
# mini-build fail-closed (objetos + DTB + testes das lanes reais)
bash scripts/mini-build.sh

# DTB do rodin
bash scripts/build-rodin-dtb.sh

# QEMU smoke da Image (machine virt, ≤60s)
bash scripts/qemu-smoke-rodin.sh --self-test
```

Build pesado roda no PC de casa (`deivihome`, `-j12 nice -n 10`, 1 por vez),
nunca na VM. Artefatos (`Image`, `.dtb`) não são versionados.
Recibo do build PASS do fix de defconfig (lane 26, sobre `033dbd7`+fix)
em `lab/metodologia-73/26-build-recibo/`; build da árvore `f043fc2`
inteira aguarda o CI fechar.

## 🚦 Gates até o primeiro boot

| Gate | O quê | Estado |
|---|---|---|
| G0 | identidade/proveniência | PARTIAL |
| G1 | estático/CI | FAIL |
| G2 | build | PARTIAL |
| G3 | QEMU smoke | STALE |
| G4 | DT/HW offline | PARTIAL |
| G5 | autorização de flash do Deivison | 🔒 |

## ⚠️ Avisos que salvam o aparelho

- **Nunca** `fastboot reboot recovery` no POCO X7 Pro — pode hardbrickar.
  O certo é `fastboot reboot` + segurar Volume Up.
- `omajili-manbu/Xiaomi_Rodin_Kernel_Enhance` (6.18) é **NO_GO** em
  unidades de 12 GB.
- Touch Goodix tem IRQ storm medido (~135/s no 6.6); modem CCCI nunca
  deu READY (HS1 fail). Nenhum dos dois liga sem root-cause provado.

---

<p align="center">
  Feito no ecossistema <b>DeiviTech</b> · Arch Linux ARM · kernel na raça, prova antes de porcentagem 🐧
</p>
