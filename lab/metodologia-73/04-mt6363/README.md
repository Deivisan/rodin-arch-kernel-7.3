# Lane 04 — MT6363 SPMI/regulator (7.3, rodin/MT6899)

NAO-FLASHABLE, HW=0. Staging only; repo consolidado untouched
(read-only), no push, no flash/reboot/UFS.

## Verdict: do NOT write a new SPMI/regulator driver

The premise "no driver" holds only for the sparse consolidado
repo. The real 7.3 tree on the local build machine
(`muse-builds/dd-stage9/final-wt`, O=`build-7.3-shared`) already
has upstream `drivers/regulator/mt6363-regulator.c` (905 lines,
Collabora), `CONFIG_REGULATOR_MT6363=y`, built
`mt6363-regulator.o`, `CONFIG_SPMI=y`, `CONFIG_SPMI_MTK_PMIF=y`,
and binding `mediatek,mt6363-regulator.yaml`. A second driver
would be a duplicate. The real gaps are DTS shape + parent
binding + SPMI IRQ domain.

## Facts measured

- Consolidado `mt6899-mt6363.dtsi`: `mt6363: main-pmic@4` under
  `&spmi`, `compatible="mediatek,mt6363"`, `reg=<0x4 0>`,
  `status="disabled"`, 36 vendor rails under `regulators{}`,
  no always-on/boot-on, no supply wired. Vendor
  `interrupts=<4>` deliberately omitted (malformed under 3-cell
  GIC parent).
- BUG in-tree: `scripts/check-rodin-mt6363-disabled.py` still
  requires `interrupts = <4>;` and FAILs (rc=1) on the real
  fragment. Fix belongs to that checker's lane; this lane's
  checker encodes the omission as required.
- Upstream driver: platform driver, child of the SPMI device,
  matches `mediatek,mt6363-regulator`, reads required `reg`
  (base) from the child, registers 35 rails (10 buck + 25 LDO),
  probe reads PMIC (wake/trap), selects VEMC bank, needs SPMI
  IRQ domain (`-EPROBE_DEFER` without it). Enabling it actuates;
  disabled DTS is the fail-closed gate.
- Real-tree rodin DTS is ahead of consolidado: `pmic@4` with
  `interrupts=<4>`, `regulators{compatible=
  "mediatek,mt6363-regulator"; status="disabled";}` and only
  4 rails (vemc/vufs18/vufs12/vio18), spmi bus disabled — but
  still no `reg` base, so upstream probe would fail reading it.
- `reg` base value is UNVERIFIED: header addresses look absolute
  (max_register 0x1f90) suggesting `<0x0>`, but no upstream DTS
  example exists in-tree. Do not invent; confirm from vendor/
  upstream before enabling anything.

## GAPs vs upstream (checker prints them)

1. `regulators{}` in consolidado lacks upstream compatible +
   required `reg` base.
2. Vendor `regulator-compatible` shape; upstream matches rail
   node names directly.
3. Renames: `vio075->vio0p75`, `vrf09->vrf0p9`,
   `vrfio18->vrf-io18`.
4. `isink-load` has no upstream descriptor (36 vendor vs 35).
5. Input supplies (`vsys-*-supply`, `vs1-ldo1-supply`, ...) from
   the upstream binding are not described anywhere yet.
6. No parent `mediatek,mt6363` binding upstream (draft here).
7. SPMI IRQ domain / RCS absent; master behind USID 4 unmeasured.

## Deliverables here

- `drivers/mfd/mt6363-rodin-guard.c` — fail-closed skeleton,
  `spmi_driver` matching `mediatek,mt6363`, probe `-ENODEV`,
  zero SPMI/regmap/regulator actuation. NOT to merge as-is;
  removal condition in its header.
- `Documentation/devicetree/bindings/mfd/mediatek,mt6363.yaml`
  — parent binding draft (example disabled, no always-on).
- `scripts/check-mt6363-lane.py` — checker vs real consolidado
  DTS + guard + binding; GAPs printed, invariants FAIL closed.
- `tests/test_mt6363_lane.py` — 16 cases (baseline + negatives:
  enable, always-on/boot-on, wrong slave, interrupts restored,
  supply wired, rail renamed, empty/false, guard actuating...).
- `Makefile` — external-module build for the guard.

## Verification (2026-12-26)

- checker: PASS (6 GAP lines) rc=0
- tests: 16/16 PASS
- binding yaml: parses PASS (dtbs_check not run: no schema
  harness in staging; run in real tree at integration)
- guard `.o` on the local build machine NVMe `~/.cache/73-mt6363-lane04/`
  (sha256 5e9f22c3...c0c9 matches staging): `CC [M]` PASS,
  aarch64 ELF relocatable 145024 B; undefined symbols only
  `__spmi_driver_register`, `driver_unregister`, `_dev_err`
  (zero regmap/regulator). checkpatch: 0 errors, 0 warnings.
- `.ko`/modpost FAIL: `Module.symvers` missing under the shared
  O= (`~/.cache/rodin-build-7.3/`), unrelated to this code;
  `.o` was the ask. Do not rebuild shared O= from this lane.
- Not touched: `mt6363-reference-intake` on the local build machine is the
  6.6 vendor auxadc reference lane, different scope.

## Next lane (gated, in order)

1. Fix in-tree checker interrupts expectation.
2. Reshape consolidado DTS to upstream binding (compatible +
   verified `reg`, renames, drop isink or upstream it, input
   supplies), still disabled, dtc + dtbs_check in real tree.
3. SPMI IRQ domain + USID-4 master measurement on the local build machine.
4. Only then, consumers disabled + Deivison's explicit OK
   before any enable/always-on/supply wiring (UFS vemc is boot
   storage — last, never first).
