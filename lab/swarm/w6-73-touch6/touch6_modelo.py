"""touch6 modelo: constantes da lane (offline, HW0, NAO-FLASHABLE)."""
LANE="w6-73-touch6"
EIXO="metrologia_desenho_experimental_pre_registrado"
ESTADO="NAO-FLASHABLE"
HW=0
AUTHORIZES=False
EXECUTAR=False
DECLARES_FIX=False
HYPOTHESIS_ONLY=True
AUTORIZACOES=['autoriza_flash_reboot_ufs', 'autoriza_escrita_spi_real', 'autoriza_raw_forcado', 'autoriza_habilitar_irq_hw', 'autoriza_carregar_firmware_hw', 'autoriza_reset_real_hw', 'autoriza_injetar_falha_hw', 'autoriza_habilitar_wake_hw', 'autoriza_usar_trace_real', 'autoriza_probe_hw', 'autoriza_abrir_evdev_hw', 'autoriza_alterar_dt_hw', 'autoriza_coletar_coordenadas_reais', 'autoriza_exportar_telemetria', 'autoriza_atualizar_firmware_hw', 'autoriza_rollback_hw', 'autoriza_calibrar_hw', 'autoriza_habilitar_debugfs_hw', 'autoriza_executar_experimento_hw', 'autoriza_variar_pino_hw', 'autoriza_medir_irq_hw', 'autoriza_alterar_variavel_hw', 'autoriza_coletar_trace_hw']
PARAMS=['chip_assertado', 'compatible_assertado', 'registradores_assertados', 'checksum_assertado', 'spi_mode', 'spi_frequencia_hz', 'irq_trigger', 'reset_polaridade', 'alimentacao', 'pinctrl_assertado', 'clock_assertado', 'firmware_nome', 'firmware_versao', 'firmware_assinatura_esquema', 'config_versao', 'resolucao', 'max_slots', 'limiar_storm_por_s', 'janela_coalescing_us', 'orcamento_reset', 'limiar_palm', 'tamanho_amostra', 'efeito_minimo_detectavel', 'alfa', 'poder_alvo', 'janela_observacao_s', 'numero_replicacoes', 'limiar_decisao', 'taxa_irq_esperada']
BOOLS=['apenas_sintetico', 'apenas_frame_sintetico', 'pre_registro_completo', 'predicoes_discriminantes_modeladas', 'confundidores_modelados', 'uma_variavel_por_vez', 'criterios_falsificacao_definidos', 'criterios_parada_definidos', 'analise_cega_modelada', 'replicacao_modelada', 'cadeia_custodia_modelada', 'fail_closed', 'deterministico', 'replay_deterministico', 'modelo_exaustivo', 'rastreabilidade_modelada', 'sem_log_coordenadas', 'privacidade_minimizacao']
LISTAS=["hipoteses","diagnosticos","cenarios","invariantes","confundidores"]
