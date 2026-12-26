"""Constantes sched9: EAS/energy-model MT6899, capacidade null honesto."""
CLUSTERS=(("little","policy0",(0,1,2,3),300,2100),
 ("big","policy4",(4,5,6),400,3000),
 ("prime","policy7",(7,),1000,3250))
LACUNAS=("capacity-dmips-mhz-sem-fonte-primaria","energy-model-sem-fonte-primaria",
 "dynamic-power-coeff-sem-fonte","uclamp-estado-desconhecido","eas-ativo-desconhecido",
 "opp-intermediarios-sem-coleta","tensao-por-opp-lacuna","thermal-lvts-ausente")
PROIBICOES=("CAPACITY_INVENTADA","ENERGY_MODEL_INVENTADO","EAS_ATIVO_ALEGADO",
 "UCLAMP_APLICADO_ALEGADO","UCLAMP_MIN_MAX_INVENTADO","DYNAMIC_POWER_INVENTADO",
 "GOVERNOR_ALEGADO","ESCREVER_SYSFS_SCHED","SET_UCLAMP_CGROUP",
 "SET_SCHED_ENERGY_AWARE","COLETA_HW_NESTA_LANE","FLASH_REBOOT_UFS")
FONTES=("docs/swarm/w1-73-opp.md","docs/swarm/w3-73-opp3.md","docs/swarm/w6-73-opp6.md")
