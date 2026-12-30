#!/usr/bin/env bash
# run-lane-tests.sh N/TOTAL -- shard deterministico dos testes das lanes
# reais (extraido do step "testes lanes reais" do job mini, mini-build).
# NAO-FLASHABLE, HW=0. Fail-closed: nenhum rc mascarado.
#
# Uso: bash scripts/ci/run-lane-tests.sh 1/2
#      bash scripts/ci/run-lane-tests.sh 2/2
#
# Lista unica: glob test_73_real_* + test_rodin_audio_* + explicitos,
# deduplicada com sort -u (check que casa glob E explicito roda 1x).
# Shard: round-robin sobre a lista ordenada -- o arquivo de indice i
# (0-based) roda no shard (i % TOTAL) + 1. Mesma arvore => mesma
# particao; shards sao disjuntos e a uniao cobre a lista inteira.
# Inserir/remover arquivo desloca os indices seguintes entre shards,
# mas nunca duplica nem perde arquivo.
#
# Fail-closed (identico ao step original, sem afrouxar):
# - argumento fora de N/TOTAL com 1 <= N <= TOTAL: FAIL
# - qualquer explicito ausente: FAIL nos DOIS shards (checagem antes
#   do shard; renomear/apagar nao pode passar verde num shard so)
# - qualquer glob vazio: FAIL
# - shard com ran=0 (ex.: TOTAL maior que a lista): FAIL
# - rc de qualquer unittest propaga (set -e, sem mascaramento)
set -euo pipefail

if [ "$#" -ne 1 ]; then
  echo "FAIL: uso: $0 N/TOTAL (ex.: 1/2)" >&2
  exit 1
fi
shard_arg="$1"
if ! [[ "$shard_arg" =~ ^([1-9][0-9]*)/([1-9][0-9]*)$ ]]; then
  echo "FAIL: shard invalido: '$shard_arg' (esperado N/TOTAL, ex.: 1/2)" >&2
  exit 1
fi
shard_n="${BASH_REMATCH[1]}"
shard_total="${BASH_REMATCH[2]}"
if [ "$shard_n" -gt "$shard_total" ]; then
  echo "FAIL: shard $shard_n maior que total $shard_total" >&2
  exit 1
fi

# explicitos fora dos globs: ausente/renomeado = FAIL, nunca skip
# lane orfaos-restantes: 6 testes canonicos das celulas doc 21/21
# (doc-cells so exigia existencia; agora rodam) + roadmap + pares
# lvts restantes (dts-exact/efuse/lvts39). Enforcement apenas:
# nenhuma celula nova, placar nao muda (anti-double-count).
# silencioso. D-SENS onda12: test_iio_buffer_kfifo_espelhos.py
# (lane1926) estava orfao (fora de explicitos e da sintaxe do
# ci-guardas); entra aqui, test -f do loop reprova rename nos 2 shards.
# Lista copiada 1:1 do step do job mini; check novo fora
# dos globs entra aqui (sintaxe ci-guardas cobre tests/test_*.py).
# noite-2112 orfaos: +57 unittest +11 script-style que PASSAM na
# arvore 5579580 pos-lanes 04/07/10 (execucao local 100 orfaos
# nao-swarm: 64 pass, 34 fail mortos, readme_status pin placar
# velho descartado; apmixedsys/clk/mt6363-consumers/panel_o10
# corrigidos pelas lanes e plugados; 296 swarm lab/fixtures =
# papel double-count fora).
# Enforcement apenas: zero celula nova, placar nao muda.
# noite-2242: +6 testes das lanes 01/02/04/05/06/09 (orfaos fora
# dos globs); lane07/08/10 rodam no mini-build. HW=0.
# backlog-2309 lane10: orfaos restantes plugados (dedupe noite-2242:
# clk-rates/hw-ccf/lvts-calib/iocfg-eint ja estavam); +testes lanes
# 01/02. 26 FAIL mortos e readme_status (pin velho) fora. HW=0.
# noite-0650 lanes05/07/08/09: +13 testes orfaos plugados
# (reserved-memory/host-C/irq-pmdomain/clocks-mt6363); HW=0.
# noite-0753 caca3b lane04: ultimo orfao da baseline plugado
# (test_pinmux_conflicts_v2, script-style: main roda os test_*;
# discover acharia 0 TestCase). Baseline de testes zerada.
# prompts60 lane44: teste fora dos globs entra em explicitos (anti-orfao)
# fixer-ci 1726996: 6 testes orfaos prompts60 plugados (exercitam
# checkers defconfig-baselines/usb-phy/typec/ufs/usb-mtu3)
# wiring lote B+gates: orfaos usb_mtu3/touch09/bateria/gps_gate/
# patch_primario_4 + l9_gates_mutantes na mega-linha (ratchet
# check-ci-orfaos nao le explicitos+=); dedupe ufs_object_symbol.
# lane39 fixer-b12: teste watchdog exact-pins orfao em
# 456942b plugado na mega-linha (check-ci-orfaos testes-a).
# lane28 fixer-b4: cruzamento compatibles na mega-linha (orfao
# novo em 1c08693); host C wdt/battery via test_host_orfaos.
# vigia-2003 lane4: contrato probe DSC MT6899 (disabled-first +
# exactly-one reg/IRQ + irq==0 -ENXIO) na mega-linha (anti-orfao).
explicitos=(scripts/test-check-rodin-usb-phy.py scripts/test_check_rodin_defconfig_baselines.py tests/test_rodin_typec_no_fake_pd.py tests/test_rodin_ufs_mt6899_compat.py tests/test_rodin_ufs_object_symbol.py tests/test_rodin_usb_mtu3_xhci_guard.py tests/test_73_clk_pinctrl_image.py tests/test_qemu_smoke_rodin.py tests/test_check_rodin_usb_disabled.py tests/test_pinctrl_mt6899.py tests/test_rodin_tripleclaim_10005000.py tests/test_rodin_pinmux_claims.py tests/test_rodin_watchdog_rtc_suspend.py tests/test_scp_sensorhub_checker.py scripts/tests/test_check_rodin_keypad_kpd.py tests/test_rodin_serial_uart_ap.py tests/test_iio_buffer_kfifo_espelhos.py tests/test_check_rodin_gps_connsys.py tests/test_lvts_mt6899.py tests/test_mt6375_rodin_charger.py tests/test_check_fingerprint_disabled.py tests/test_connsys_disabled_checker.py tests/test_connsys_mt6899.py tests/test_check_rodin_gpu_mali_disabled.py tests/test_rodin_storage_guard.py tests/test_rodin_ufs_failclosed.py tests/test_rodin_ufs_binding.py tests/test_rodin_doc_cells.py tests/test_rodin_i2c_spi_bindings.py tests/test_apply_check_series.py tests/test_check_rodin_providers_disabled.py tests/test_check_drm_pipeline_disabled.py tests/test_check_rodin_dts_integrity.py tests/test_cpufreq_hw_mt6899.py tests/test_rodin_camera_disabled.py tests/test_rodin_nfc_ese.py tests/test_touch_node.py tests/test_check_rodin_roadmap.py tests/test_lvts_dts_exact.py tests/test_lvts_efuse_canal.py tests/test_lvts39_calib_cooling.py tests/test_battery_ext_l1915.py tests/test_certify_rodin_image.py tests/test_check_display_touch_disabled.py tests/test_check_panel_o10.py tests/test_check_rodin_clk_parents.py tests/test_check_rodin_display_panel_disabled.py tests/test_check_rodin_dtb_status.py tests/test_check_rodin_dts_orphans.py tests/test_check_rodin_mt6368_rail_consumers.py tests/test_check_rodin_phandles.py tests/test_check_rodin_pinmux_display.py tests/test_check_rodin_scpsys_hfrp_domains.py tests/test_check_rodin_status_coverage.py tests/test_check_rodin_tranche_test_defconfig.py tests/test_check_rodin_ulposc.py tests/test_chipid_discrimination.py tests/test_clk_providers_order_lane15.py tests/test_conectividade_schemas.py tests/test_cpufreq_cooling_gate.py tests/test_defconfig_clk_ext_lane1903.py tests/test_defconfig_coresight_debugfs_lane1815.py tests/test_defconfig_display_touch.py tests/test_dt_binding_upstream.py tests/test_f3_iommu_larb_ids.py tests/test_focal3683g.py tests/test_goodix_gt9916r_storm_guard.py tests/test_goodix_storm_guard_fix.py tests/test_goodix_storm_probe.py tests/test_lane14_focal_chipid_gates.py tests/test_mipi_dphy_mt6899.py tests/test_mipi_orch3_lanes2_02.py tests/test_mipi_tx_pll_mt6899.py tests/test_mt6363_supplies.py tests/test_mt6368_mt6685.py tests/test_mt6899_dtsi_includes.py tests/test_mt6899_iocfg.py tests/test_mt6899_labels_unitaddr.py tests/test_mt6899_pinfunc.py tests/test_mt6899_unit_address.py tests/test_onda5_connsys.py tests/test_patch_series.py tests/test_pcie_host_mt6991.py tests/test_plataforma_schemas.py tests/test_providers_binding.py tests/test_providers_defconfig_f7.py tests/test_qemu_initramfs_min.py tests/test_rodin_compatible_ratchet.py tests/test_rodin_gates_g0_g5.py tests/test_rodin_mmc_sd_disabled.py tests/test_rodin_pinctrl_binding_dt.py tests/test_rodin_usb_mtu3_onda23.py tests/test_smoke.py tests/test_spi0_hwv.py tests/test_staging_binder_failclosed_lane1821.py tests/test_check_modem_ccci_disabled.py tests/test_check_rodin_compatibles.py tests/test_check_rodin_dsi_mt6899_failclosed.py tests/test_check_series.py tests/test_display_ports.py tests/test_mmsys_ccf.py tests/test_orch3_01_dsi_gap.py tests/test_orch3_02_dsi_driver.py tests/test_rodin_pinmux_conflitos.py tests/test_topckgen_audit.py tests/test_apmixedsys_mt6899.py tests/test_clk_mt6899.py tests/test_check_rodin_mt6363_consumers.py tests/test_panel_o10.py tests/test_rodin_nfc_driver.py tests/test_rodin_connsys_nmea.py tests/test_check_rodin_clk_rates.py tests/test_rodin_iocfg_eint_sparse.py tests/test_mt6363_spmi_regulator_driver.py tests/test_mt6363_charger_rodin.py tests/test_lvts_calib_failclosed.py tests/test_hw_ccf_voter_failclosed.py tests/test_check_rodin_dsi_0121_retarget.py tests/test_aw21024_driver.py tests/test_check_rodin_emi_busprot.py tests/test_check_rodin_spmi_topology.py tests/test_defconfig_roundtrip_lane04.py tests/test_dt_binding_shape.py tests/test_mtk_dsi_mt6899_panel_contract.py tests/test_overlay_coverage.py scripts/ci/test_check_resolved_config.py scripts/test_check_defconfig_fonte_unica.py scripts/test_touch_dual_source.py tests/test_check_xiaomi_spi_tee_gate.py tests/test_backlog2309_02_modem_load.py tests/test_lvts_flip_gate.py tests/test_rodin_pinctrl_iocfg_eint_mapping.py tests/test_check_rodin_disp_dsc_mt6899_failclosed.py tests/test_rodin_pinmux_iocfg_eint_cross.py tests/test_rodin_touch_dual.py tests/test_check_ci_orfaos.py tests/test_mt6899_bp_seq.py tests/test_mt6899_clk_spi_pin_fields.py tests/test_lvts_convert_failclosed.py tests/test_check_negativos_am_criticos.py tests/test_check_rodin_bindings_clk_pinctrl_power.py tests/test_check_rodin_mt6363_rail_consumers.py tests/test_check_rodin_storage_disabled_sh.py tests/test_check_ufs_mt6899_gate.py tests/test_regen_defconfig_drift.py tests/test_mt6899_bp_txn.py tests/test_mt6899_hwv_seq.py tests/test_rodin_clk_mux_rates.py scripts/test_reauditoria_checker.py tests/test_check_rodin_doubleclaim_clocks_negativos.py tests/test_ok09_73_placar_ledger.py tests/test_check_rodin_cmdq_gce_disabled.py tests/test_rodin_haptics_vibrator.py tests/test_rodin_scp_rpmsg.py tests/test_check_rodin_reserved_memory.py tests/test_host_orfaos_lvts_pmdomain.py tests/test_check_rodin_interrupts.py tests/test_check_rodin_mt6368_irq.py tests/test_pmdomain_gate.py tests/test_check_rodin_i2c_spi_disabled.py tests/test_check_rodin_mt6363_disabled.py tests/test_eint_mt6899.py tests/test_mt6363_dts.py tests/test_mt6363_lane.py tests/test_mt6899_bindings_fail_closed.py tests/test_orch2v2_03_pinctrl_table.py tests/test_orch2v2_08_bindings_yaml.py tests/test_pinmux_conflicts_v2.py tests/test_consys_binding_required.py tests/test_defconfig_fronteira_exotica.py tests/test_mt6899_reg_cells_arity.py tests/test_check_rodin_provider_override_props.py tests/test_check_rodin_gpio_consumers.py tests/test_defconfig_only_fragment_baseline.py tests/test_noite0932_04_ccci_names.py tests/test_orfaos_guard.py tests/test_defconfig_drop_lane44.py tests/test_charger_fuelgauge_limits.py tests/test_rodin_touch_pen_disabled.py tests/test_scp_mailbox_allowlist.py tests/test_mt6899_hwv_cg9_pll.py tests/test_check_rodin_mt6363_spmi_path_merge.py tests/test_rodin_clocks_binding.py tests/test_rodin_suspend_driver.py tests/test_rodin_termica_doc_cells.py tests/test_rodin_charger_doc_cells.py tests/test_rodin_usb_mtu3_gate.py tests/test_09_touch_camera_fprint.py tests/test_rodin_bateria_et7480.py tests/test_rodin_gps_gate.py tests/test_rodin_patch_primario_4.py tests/test_l9_gates_mutantes.py tests/test_check_rodin_compatibles_cruzamento.py tests/test_rodin_quatro_celulas_offline.py tests/test_rodin_watchdog_rtc_exact_pins.py tests/test_gt9916r_contact_contract.py tests/test_mtk_disp_dsc_mt6899_probe_contract.py tests/test_rodin_power_claim_unico.py tests/test_rodin_clocks_provider_cells.py)
# lane8 orfaos @4c435d9: guardrail-d8 (explicitos+= roda nos
# shards; ratchet conta o teste pela execucao direta no guardas)
# lane5 fix-a78: explicitos+= removido (invisivel ao ratchet
# check-ci-orfaos e duplicava o run; plug real = execucao
# direta checker+teste no ci-guardas, a78d609). HW=0.
# lanes-2105 (01 clocks/05 termica/06 charger): testes dentro da
# mega-linha acima -- ratchet check-ci-orfaos nao le explicitos+=
# nem python3 -m unittest; fora dela viram orfaos novos (FAIL).
# lane05-sem-neg-am: negativos CLI dos 3 checkers A-M criticos
# (mt6363 orfao/defasado, defconfig sem tests/, clk-spi so memoria).
for t in "${explicitos[@]}"; do
  test -f "$t" || { echo "FAIL: teste explicito ausente: $t" >&2; exit 1; }
done

# caca5 lane06: gate anti skip-silencioso. Estatico (AST+allowlist)
# roda nos 2 shards antes de qualquer teste; runtime abaixo reprova
# skipped fora da allowlist (unittest rc=0 mesmo com tudo skipped).
test -s scripts/ci/check-skip-silencioso.py
test -s scripts/ci/skip-allowlist.txt
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/ci/check-skip-silencioso.py
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/ci/check-skip-silencioso.py --self-test

shopt -s nullglob
reais=(tests/test_73_real_*.py)
audios=(tests/test_rodin_audio_*.py)
[ "${#reais[@]}" -gt 0 ] && [ "${#audios[@]}" -gt 0 ] || { echo "FAIL: glob de testes vazio" >&2; exit 1; }

# sort -u: lista unica ordenada, base da particao deterministica.
mapfile -t testes < <(printf '%s\n' "${reais[@]}" "${audios[@]}" "${explicitos[@]}" | sort -u)

ran=0
for i in "${!testes[@]}"; do
  if [ $((i % shard_total)) -ne $((shard_n - 1)) ]; then
    continue
  fi
  t="${testes[$i]}"
  echo "== [$shard_n/$shard_total] $t"
  # orfaos noite-2112: 11 testes script-style (sem TestCase; unittest
  # discover = NO TESTS rc5) rodam direto; rc propaga igual (set -e).
  case "$t" in
    scripts/*) PYTHONDONTWRITEBYTECODE=1 python3 -B "$t" ;;
    *) case " tests/test_mt6363_lane.py tests/test_check_modem_ccci_disabled.py tests/test_check_rodin_compatibles.py tests/test_check_rodin_dsi_mt6899_failclosed.py tests/test_check_series.py tests/test_display_ports.py tests/test_mmsys_ccf.py tests/test_orch3_01_dsi_gap.py tests/test_orch3_02_dsi_driver.py tests/test_rodin_pinmux_conflitos.py tests/test_topckgen_audit.py tests/test_panel_o10.py tests/test_mt6899_bp_seq.py tests/test_mt6899_bp_txn.py tests/test_mt6899_hwv_seq.py tests/test_rodin_clk_mux_rates.py tests/test_pinmux_conflicts_v2.py tests/test_rodin_ufs_object_symbol.py tests/test_charger_fuelgauge_limits.py tests/test_check_rodin_mt6363_spmi_path_merge.py tests/test_rodin_suspend_driver.py tests/test_rodin_bateria_et7480.py " in
    *" $t "*) PYTHONDONTWRITEBYTECODE=1 python3 -B "$t" ;;
    *) log_unittest="$(mktemp)"
       if PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -p "$(basename "$t")" -v >"$log_unittest" 2>&1; then
         rc_unittest=0
       else
         rc_unittest=$?
       fi
       cat "$log_unittest"
       if [ "$rc_unittest" -ne 0 ]; then
         rm -f "$log_unittest"
         exit "$rc_unittest"
       fi
       PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/ci/check-skip-silencioso.py --runtime-log "$log_unittest" --arquivo "$t"
       rm -f "$log_unittest" ;;
    esac ;;
  esac
  ran=$((ran + 1))
done

# fail-closed: shard vazio nao pode deixar o CI verde.
if [ "$ran" -eq 0 ]; then
  echo "FAIL: shard $shard_n/$shard_total nao rodou nenhum teste (lista total: ${#testes[@]})" >&2
  exit 1
fi
echo "testes lanes reais OK: shard $shard_n/$shard_total rodou $ran de ${#testes[@]} arquivos"
