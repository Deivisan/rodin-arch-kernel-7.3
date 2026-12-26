"""Modelo puro devfreq10: desenho DDR/GPU, sem HW, sem enable."""
DOMINIOS=("ddr-emi","gpu-mali")
EVIDENCIAS=("nenhuma","sintetica","qemu")
GOVERNORS_GENERICOS=("passive","performance","powersave","simple_ondemand","userspace")
GATES=("inventario-ro-rodin","frequencias-com-fonte-primaria","tensao-por-opp-com-fonte","thermal-cooling-provado","dono-unico-devfreq","ok-explicito")
VEREDITOS={"ddr-emi":"bloqueado-ddr-sem-frequencias-nem-dono","gpu-mali":"bloqueado-gpu-sem-frequencias-nem-dono"}
PROIBIDOS=tuple(sorted(("devfreq-governor-write","devfreq-max-freq-write","devfreq-min-freq-write","devfreq-polling-write","devfreq-set-freq","fastboot","flash","gpu-devfreq-enable","ddr-dvfs-enable","opp-table-inventada","reboot","slot-switch","suspend","sysfs-write","ufs-write")))
def decidir(dominio,evidencia):
    if dominio not in DOMINIOS: raise ValueError("dominio desconhecido")
    if evidencia not in EVIDENCIAS: raise ValueError("evidencia desconhecida")
    faltam=list(GATES)
    if evidencia!="nenhuma": faltam.append("evidencia-nao-prova-hw")
    return {"dominio":dominio,"evidencia":evidencia,"veredito":VEREDITOS[dominio],"faltam":faltam,"authorizes":False,"enable_liberado":False,"frequencias_hz":None,"governor_selecionado":None}
def matriz_esperada():
    return [{k:v for k,v in decidir(d,e).items() if k in ("dominio","evidencia","veredito","faltam")} for d in DOMINIOS for e in EVIDENCIAS]
