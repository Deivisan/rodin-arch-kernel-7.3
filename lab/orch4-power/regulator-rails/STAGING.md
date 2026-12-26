# STAGING regulator-rails — orch4 power/thermal/charger (7.3 rodin MT6899)
NAO-FLASHABLE, HW=0, nenhum rail ligado, sem push/merge, worktree intacta.
Base auditada: ~/workspace/kernel/orch73/orch4-power/arch/arm64/boot/dts/mediatek (28 arquivos)

## Achados
- MT6368: 23 rails descritos (vbuck1-6 + 17 LDO), cadeia spmi/mt6368 disabled.
- MT6685: 0 regulators (so mt6685_mfd+mt6685_rtc disabled); mt6685-consys
  citado em mt6899-connsys.dtsi sem no descrito.
- Supplies em codigo: 0. Always-on/boot-on em codigo: 0 (vendor VUSB/VANT18
  e SX9373/VRF18_AIF corretamente nao copiados). Refs orfas em codigo: 0.
- Orfaos reais: 21/23 rails sem consumidor em codigo (so vio28/vibr tem
  override de placa 1.8/3.0V, nao supply). Ligar SPMI+driver assim expoe
  rail "unused" a desligamento pelo regulator core = risco CPU/firmware.
- Providers ausentes (consumidor em comentario, label inexistente):
  mt6363_vbuck2, mt6363_vsram_apu, mt6363_vufs18, mt6363_vio18, mt6363_vemc
  -> PMIC principal MT6363 inteiro nao descrito; bloqueia apu/fingerprint/
  mmc2/ufs. Tambem nao identificados: mali-supply, smi-supply, proc1..4-supply.
- Supplies faltantes (so comentario): panel vio18/vibr30, touch iovdd=vtp,
  fingerprint vfp/vibr, apu vapu=vbuck2, mmc vmch_eint_high/vmc, sensors pwm=vio28.
- Sem vin-supply; ranges LDO genericos (1.2-3.5 / 0.6-2.1V) nao medidos;
  vmch_eint_high/low parecem pseudo-rails, confirmar antes de usar como vmmc.
- Comentario aninhado fragil em mt6899.dtsi:544-583 (/* dentro de /*, fecha
  no primeiro */) — valido, mas qualquer edicao pode vazar texto p/ codigo.

## Arquivos (sha256)
- check_regulator_rails.py 1354521f1a3bd6886343b28f7f107b1ae0b06c7063195c96c6980fe5592d6b7f
- audit.json 7c0b64339f035a90f1d60253c2a3afa571812362be438ea9dfcf5085e19ec718
- rails-inventory.md 7304157fc29432350dfc9cc728eb7b72af43e4e40a708a2baac33fa54a7e73bd
- proposed/0001-board-constraints-disabled.dtsi.txt e6ef1a0140e68a54eb5f8fc2c356dfb9aa14543a33b2acd9020f0f58be529681
- proposed/0002-consumer-supplies-map.md ce97f6fdea1481d1edd021bc0c9063e661468fc225da1c623056387c7d65821b
- tests/test_regulator_rails.py 620b15e922737027632290ce28b64f4003aa85ab42331ee1c58c62002b337a56
- STAGING.md (este arquivo; hash no relatorio da lane)

## Provas (timeout 60)
- checker arvore real: PASS_DISABLED_COHERENT rails=23 supplies=0 orfaos=[] exit 0
- unittest: 6/6 OK (1 positivo + 5 negativos: always-on, flip mt6368,
  supply orfa mt6363, constraint fora do range, rail removido)
- dtc/dtbs_check/QEMU/HW: NAO-RODADO (staging nao toca worktree)
Reproduzir: python3 check_regulator_rails.py <dts-dir> --json ;
python3 -m unittest discover -s tests -v
