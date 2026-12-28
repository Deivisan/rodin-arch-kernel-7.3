# Rebase total 7.3 — preparação (árvore real)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Data: 2026-12-26. Estado: **NAO-FLASHABLE, HW=0, placar offline 54/190 (28,42%)**.
Ordem vigente: sem novos spawns, lanes de papel pausadas, preparar a migração
para a árvore real do kernel. Nenhum flash/reboot/UFS-write sem OK explícito
do Deivison.

## 1. Inventário medido (2026-12-26, main `247fc5c`)

Repo `Deivisan/rodin-arch-kernel-7.3`: **11.143 arquivos, 100% papel**.

| Área | Arquivos | Natureza |
|---|---:|---|
| `lab/swarm/**` | 10.545 | checkers/matrizes/fixtures desenho presença-null |
| `docs/swarm/**` | 297 | doc por lane |
| `tests/**` | 297 | unittest por lane |
| `.github/**` | 2 | mini-build + qemu-smoke (fail-open conhecido) |

- Arquivos `.c/.h/.patch` de kernel: **0**. `.dts/.dtsi`: 26, todos fixtures
  sintéticas (opp11, qemu3), nenhum DTS real do mt6899/rodin.
- A série real de patches **não está neste repo**: base 7.3.11, série
  0105–0112 (HEAD `48245b351f5a`), enable gradual 0113–0118, display
  0119–0122 BLOCKED — vive fora daqui (repo privado/local build machine). Antes do
  rebase, confirmar localização e hash exatos na fonte; não reconstruir de
  memória.
- Staging local preservado: 584 diretórios `*73*staging*` em
  `~/workspace/kernel/` (lanes w1–w17). Lanes papel pausadas em 2026-12-26:
  xattr17/acl17 concluídas em staging **não consolidadas**; fallocate17,
  mmap17, sendfile17, copyrange17, statx17, getdents17 interrompidas.
  Nada disso entra na árvore real como código.

## 2. O que o papel vale na árvore real

- **Vale como guarda:** checkers fail-closed viram testes de regressão do
  desenho (presença null, sem alegação HW, sem IP/caminho-home/segredo).
  Ficam em `lab/` congelado, fora do caminho de build.
- **Vale como especificação:** matrizes DT (52 bloqueios, 44 fixes, sinergia
  de pares 0), gates G0–G5, defconfig fragmento (12 `=y`, 10 null, 5 nulos
  bloqueiam promoção), quarentenas (áudio DL0/FS19xx, touch IRQ ~135/s,
  modem CCIF UNBOUND, câmera sem pipeline).
- **Não vale como código:** nenhum checker é driver, nenhum fixture é DTS,
  nenhum PASS offline sobe placar. Placar só sobe com prova HW + offline.

## 3. Estrutura alvo da árvore real

```text
kernel/            # árvore 7.3.11 upstream (submodule ou import pinado por hash)
patches/rodin/     # série numerada 0105+ rebaseada, 1 patch = 1 subsistema
arch/arm64/boot/dts/mediatek/mt6899-rodin.dts   # DTS real, fonte vendor
arch/arm64/configs/rodin_defconfig              # fragmento promovido, sem null
lab/               # papel congelado (guardas), fora do build
docs/              # metodologia, gates, este plano
.github/workflows/ # mini-build fail-closed (objeto único, dtc, checkpatch)
```

Regra: patch real só entra com (a) fonte primária citada (DTS/headers vendor
do rodin-build: `mt6899.dts`, `mt6899-pinfunc.h`), (b) compila objeto único
em mini-build 1–5 min, (c) `checkpatch.pl` sem ERROR novo, (d) checker da
lane correspondente continua PASS, (e) nenhum `status="okay"` sem provider
fechado (44 fixes DT são pré-condição, não enfeite).

## 4. Ordem do rebase (por dependência, não por onda)

1. **Base:** pinar 7.3.11 upstream por hash; importar série 0105–0112 como
   está, sem "melhorar" no caminho; CI compila `vmlinux` objeto a objeto
   (mini-build), nunca kernel full no CI.
2. **DT mínimo:** `mt6899.dtsi` + `mt6899-rodin.dts` só com `uart0` okay
   (único okay explícito conhecido); resto disabled. dtc limpo no CI.
3. **Enable gradual 0113–0118:** clocks → pinctrl → IOMMU/SMI → regulators
   → OPP/cpufreq (só piso+teto, sem `opp-microvolt` inventado) → térmica
   sem cooling-maps inventado.
4. **Display 0119–0122:** segue BLOCKED até timing/DSC/rails extraídos da
   fonte; 1220×2712 sozinho não destrava.
5. **Quarentenas por último:** touch, áudio, modem, câmera, fingerprint —
   cada um exige prova HW própria e OK do Deivison; desenho papel não
   autoriza probe.
6. **Arch:** PKGBUILD real + IgnorePkg resolvido antes de qualquer pacote;
   initramfs/systemd units saem do desenho para arquivo real revisado.

## 5. CI alvo (corrige o fail-open atual)

- Remover `|| true` de python/dtc; qemu-smoke falso (`-kernel /dev/null`)
  sai ou vira boot QEMU real ≤60 s com kernel compilado no job.
- `permissions: contents: read`, `persist-credentials: false`, checkout
  pinado por SHA.
- Jobs ≤5 min: shard de testes da lane tocada (sem suíte repetida),
  `dtc` no DTS real, checkpatch nos patches tocados, build de objeto único
  dos drivers tocados. Propostas ci5/ci8/ci13 em `lab/` são a referência;
  aplicar é passo separado, com diff revisado.

## 6. Pré-requisitos antes do primeiro patch real

- [ ] Localizar e pinar a série 0105–0122 e a árvore 7.3.11 (hash exato).
- [ ] Fonte vendor mt6899 acessível (DTS + pinfunc) para citação primária.
- [ ] Build pesado só na maquina de build local: 1 por vez, `-j12` ocioso / `-j10` em
      uso, `nice -n 10`, nunca 16; VM não compila kernel.
- [ ] Decisão do Deivison: submodule upstream vs import pinado no repo.
- [ ] Gates G0–G5 nenhum cumprido hoje; flash continua proibido.

## 7. Riscos nomeados

- Rebase sem fonte primária vira papel com extensão `.c` — proibido.
- `status="okay"` em cascata sem providers = boot morto; os 44 fixes DT
  são o caminho crítico medido (k=2 desbloqueia 0/946 pares).
- Placar não se move com merge offline; HW=0 até prova no aparelho com OK.
- Rate-limit GitHub: publicação em lote via `git push`, sem API blob.
