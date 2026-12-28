# Lane 28 — gates G0-G5 reavaliados sobre f043fc2 (NAO-FLASHABLE)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Veredito: FAIL-NAO-FLASHABLE, 0/6 PASS. G0 PARTIAL, G1 FAIL, G2 PARTIAL, G3 STALE, G4 PARTIAL, G5 BLOCKED. CI run 51927585484 in_progress (mini success, kernel-mini pendente) na avaliacao. Prova: `python3 lab/metodologia-73/28-gates/check_gates28.py`.

---

# Lane 28 — gates G0–G5 reavaliação com provas novas (sem push)

2026-12-26, NAO-FLASHABLE, HW=0/190, placar offline 54/190 = 28,42%.
HEAD avaliado: main `033dbd7edde751f859f78e81b0baade08a707764`
(confirmado via `gh api` nesta lane; CI mais recente run 51920647052,
`failure`, mesmo HEAD). Schema: `docs/swarm/w1-73-gates.md` (G0 identidade,
G1 estático, G2 build, G3 QEMU, G4 DT/HW offline, G5 humano).

## Veredito honesto: FAIL-NAO-FLASHABLE, 0/6 PASS no HEAD atual

| Gate | Antes (ledger3) | Agora | Por quê (prova nova) |
|---|---|---|---|
| G0 identidade | pass-offline | **PARTIAL** ↓ | git-am 0001–0126 PASS (lane14, replay `d9fb734`, árvore limpa, tree@0104 idêntica) e 0127+0128 com objeto PASS (lane23) provam proveniência da série — mas identidade está dividida em 3 commits (main `033dbd7` × replay `d9fb734` × build PASS `2cab468`), sem `artifact_sha256` do HEAD atual (lane17 não gerou artefato) e 0127/0128 fora da série/main, só no SSD da maquina de build local. `pass-offline` era generoso: sem artefato único amarrado ao HEAD, G0 não fecha. |
| G1 estático | pending | **FAIL** | CI mini reprova `/ulposc` fora do STRUCTURAL_EXACT (lane19); `test_topckgen_audit` 7 FAIL na main, fix lane24 não integrado; checkpatch 0127/0128 com warnings (lane23). Crédito parcial: 38 células decompostas rc=0 (lanes20/25), `clocks/test` 7/7 na main (lane24) — não fecha o gate. |
| G2 build | pending | **FAIL** | Lane17: `BUILD_RC=1` no HEAD atual (6 `=m` órfãos KEYBOARD_ADC/MTK_LVTS_THERMAL/NVMEM*), sem Image/DTB. CI kernel-mini nunca compilou (parser ld.lld-18, lane19; 4 failures seguidos, nunca verde fail-closed). Fixes lane21 (defconfig) e lane19/22 (CI) existem em staging, não integrados nem provados com olddefconfig/CI. Build PASS da lane15 é do HEAD anterior `2cab468` — stale, não credita. |
| G3 QEMU smoke | pending | **STALE** | QEMU PASS só em `2cab468` (lane15: `Run /init` 0,668 s, elapsed 1 s, marcadores `RODIN_INITRAMFS_OK` — nem é a sequência exata `W1-73-QEMU-OK` do schema). No HEAD atual: `QEMU_RC=skip` (lane17), CI nunca chegou ao smoke. |
| G4 DT/HW offline | pending | **PARTIAL** | DTB compila no CI (54.733 B, 1 okay uart0, 410 nodes/164 disabled) e gps-connsys fechou o último subsistema zerado (lane25), mas checker de status reprova, placar é 54/190 com 16 células opacas (`subsystems_passed != total`), sem prova de reserved-memory e HW=0. |
| G5 humano | blocked | **BLOCKED** | Sem approver/approval_ref, rollback, bateria e backup medidos. Flash exige OK explícito do Deivison fora desta lane — inalterado. |

Leitura: as provas novas **melhoraram a proveniência** (git-am integral
126 + pmdomain compilando) e **pioraram o diagnóstico do HEAD** (build e CI
vermelhos medidos, não mais "pending"). Pending virou FAIL onde há prova
negativa; PASS antigo/stale não foi reciclado. Placar não sobe.

## Para destravar (ordem, fora desta lane)

1. Integrar lane21 (defconfig órfãos) + lane19 (parser LLD + `/ulposc`) +
   lane24 (topckgen) e provar: build na maquina de build local no novo HEAD (Image+DTB+
   QEMU com marcadores do schema) e run de CI verde nesse HEAD.
2. Integrar 0127/0128 (lane23) na série com `series`/`SHA256SUMS`
   regenerados e re-prova `git am` 0001–0128 fresh.
3. Só então reavaliar G0–G4 sobre um único commit/artefato; G5 continua
   exigindo revisão humana registrada.

## Arquivos / prova

- `gates28.json` — vereditos, blockers e sha256 das 12 evidências (lanes 14–25).
- `check_gates28.py` — fail-closed: reprova promoção de gate, flashable,
  HW>0, CI verde inventado, stale sem flag, sha adulterado.
- `test_gates28.py` — 17 testes (válido + 16 mutações).

```sh
./run.sh   # checker + testes
```
