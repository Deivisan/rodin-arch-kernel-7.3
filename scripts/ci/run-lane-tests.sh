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
# dos globs entra aqui e na lista de sintaxe do ci-guardas.yml.
explicitos=(tests/test_73_clk_pinctrl_image.py tests/test_qemu_smoke_rodin.py tests/test_check_rodin_usb_disabled.py tests/test_pinctrl_mt6899.py tests/test_rodin_tripleclaim_10005000.py tests/test_rodin_pinmux_claims.py tests/test_rodin_watchdog_rtc_suspend.py tests/test_scp_sensorhub_checker.py tests/test_iio_buffer_kfifo_espelhos.py tests/test_check_rodin_gps_connsys.py tests/test_lvts_mt6899.py tests/test_mt6375_rodin_charger.py tests/test_check_fingerprint_disabled.py tests/test_connsys_disabled_checker.py tests/test_connsys_mt6899.py tests/test_check_rodin_gpu_mali_disabled.py tests/test_rodin_storage_guard.py tests/test_rodin_ufs_failclosed.py tests/test_rodin_ufs_binding.py tests/test_rodin_doc_cells.py tests/test_rodin_i2c_spi_bindings.py tests/test_apply_check_series.py tests/test_check_rodin_providers_disabled.py tests/test_check_drm_pipeline_disabled.py tests/test_check_rodin_dts_integrity.py tests/test_cpufreq_hw_mt6899.py tests/test_rodin_camera_disabled.py tests/test_rodin_nfc_ese.py tests/test_touch_node.py tests/test_check_rodin_roadmap.py tests/test_lvts_dts_exact.py tests/test_lvts_efuse_canal.py tests/test_lvts39_calib_cooling.py)
for t in "${explicitos[@]}"; do
  test -f "$t" || { echo "FAIL: teste explicito ausente: $t" >&2; exit 1; }
done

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
  PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -p "$(basename "$t")" -v
  ran=$((ran + 1))
done

# fail-closed: shard vazio nao pode deixar o CI verde.
if [ "$ran" -eq 0 ]; then
  echo "FAIL: shard $shard_n/$shard_total nao rodou nenhum teste (lista total: ${#testes[@]})" >&2
  exit 1
fi
echo "testes lanes reais OK: shard $shard_n/$shard_total rodou $ran de ${#testes[@]} arquivos"
