"""Matriz w12-73-bt12: desenho HCI travado por BD_ADDR placeholder pendente.
NAO-FLASHABLE, HW=0, authorizes=false. Sem endereco real."""
SCHEMA="w12-73-bt12/v1"
VERDICTS={"PASS":0,"BLOCK":2,"DEFER":3}  # PASS inalcancavel nesta lane
GATES={
 "G0":"schema exato/tipos estritos/redacao/vazamento",
 "G1":"identidade kernel/device/soc + HW0",
 "G2":"BD_ADDR placeholder pendente travado (teto DEFER)",
 "G3":"desenho HCI: transporte/framing/filas limitadas",
 "G4":"ciclo de vida: reset ordenado/timeout/retry/teardown/recovery",
 "G5":"claims HCI/BlueZ proibidos com placeholder/HW0",
 "G6":"acoes fisicas proibidas",
 "G7":"proveniencia offline fresca atomica redigida",
}
RESET_SEQUENCE=["power_state_declared","reset_assert_declared","controller_state_unknown_declared","hci_reset_declared","bd_addr_placeholder_check_declared","ready_gate_blocked_declared"]
TRANSPORTS={"vhci_bridge_design","chrdev_beif_no_hci","hci_uart"}
TOP_KEYS={"schema","kernel","device","soc","flashable","authorizes","executes","hw_validated","placar_hw_pct","identity","hci_design","actions","provenance"}
IDENTITY_KEYS={"bd_addr_state","bd_addr_token","bd_addr_real_present","provisioning_pending","unique","persisted"}
DESIGN_KEYS={"transport","uart_node_proven","framing","queues","lifecycle","claims"}
FRAMING_KEYS={"command_channel","event_channel","acl_channel","sco_channel","length_bounds_declared","malformed_frame_drop"}
QUEUE_KEYS={"max_command_queue","max_event_queue","max_acl_queue","command_credits_declared","backpressure_declared"}
LIFECYCLE_KEYS={"reset_sequence","power_ownership_exclusive","teardown_designed","error_recovery_designed","timeout_ms","max_retries","retry_without_reset"}
CLAIM_KEYS={"hci0_ready","bluez_ready","pairable","discoverable","bonding_ready"}
ACTION_KEYS={"open_radio","pair","write_nvram","flash","dl0","ufs_write"}
PROV_KEYS={"source","age_s","atomic","redacted"}
BOUNDS={"max_command_queue":(1,64),"max_event_queue":(1,256),"max_acl_queue":(1,1024),"timeout_ms":(100,10000),"max_retries":(0,3),"age_s":(0,86400)}
