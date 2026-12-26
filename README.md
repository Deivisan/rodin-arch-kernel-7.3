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
🚦 Gates       G0 ✅ · G1–G4 ⏳ · G5 🔒 (flash bloqueado)
🌿 Branches    só main — 59 branches swarm/* consolidadas e apagadas
```

**Por que a porcentagem não subiu (honesto):** o placar só move com prova
nova auditada célula a célula. O trabalho de 26/12 foi código real —
DTS, drivers esqueleto fail-closed, defconfig, build e QEMU — mas quase
tudo segue `disabled` (208 nós disabled, 1 `okay`: o `uart0`) e a prova
forte de build é da árvore irmã stage16, não de um build único desta
`main`. Crédito sem decomposição das 54 células seria double-count.
Então: **28,42% offline, HW 0** — até a reauditoria registrar as células.

| Prova | Resultado |
|---|---|
| Série de patches 0001–0122 | `git am` limpo sobre Linux 7.3.11 pinado, 122 commits |
| `Image` + DTB (0001–0112) | compilou no deivihome, `BUILD_RC=0`, Image 23.906.312 B |
| QEMU smoke (`virt`) | boot até o VFS em ~1 s (`QEMU_SMOKE_OK`); DTB rodin na `virt` falha no GIC, diagnosticado |
| DTB consolidado | `dtc` PASS, 48.865 B, exatamente 1 nó `okay` (`uart0`) |
| defconfig | 1.462 linhas, round-trip `olddefconfig`/`savedefconfig` idêntico |
| CI `mini-build` | fail-closed (sem `\|\| true`); última run na `main` **falhou** — vermelho honesto, em correção |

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
- **Patches** — série `patches/rodin/0001–0122` com `series` + `SHA256SUMS`;
  0113–0122 (enable) são **proposta**, fora do build padrão.
- **defconfig** — `arch/arm64/configs/rodin_defconfig` a partir do vendor,
  sem binder/KASAN/debug de Android; 82 símbolos vendor caídos auditados
  em `docs/real/73-defconfig-dropped-audit.md`.
- **CI honesto** — `mini-build` (1–5 min, sem verde falso) e `qemu-smoke`
  fail-closed: sem script/prova, é FAIL, nunca PASS.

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

## 🚦 Gates até o primeiro boot

| Gate | O quê | Estado |
|---|---|---|
| G0 | inventário de hardware/vendor | ✅ |
| G1 | DT/compatible completos | ⏳ |
| G2 | clocks/power/IOMMU providers | ⏳ |
| G3 | drivers + firmware | ⏳ |
| G4 | userspace/térmica/OPP | ⏳ |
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
