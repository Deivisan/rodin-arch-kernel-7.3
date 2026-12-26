# Mapa supply proposto (so quando provider+driver existirem; consumidores disabled)
| consumidor | prop | rail | estado hoje |
|---|---|---|---|
| panel1/2 | vio18-supply | mt6368_vio28 1.8V | comentario; constraint OK |
| panel1/2 | vibr30-supply | mt6368_vibr 3.0V | comentario; constraint OK |
| touch focal/goodix | iovdd(_focal)-supply | mt6368_vtp 1.8V | comentario; constraint proposta 0001 |
| fingerprint | vfp-supply / vibr-supply | mt6368_vfp / mt6368_vibr | comentario; vfp sem tensao |
| fingerprint | vufs18-supply | mt6363_vufs18 | PROVIDER AUSENTE |
| apu_top_3 | vapu/vsram/vcore | mt6368_vbuck2/mt6363_vsram_apu/mt6363_vbuck2 | 2 providers ausentes |
| mmc1 | vmmc/vqmmc (vendor) | mt6368_vmch_eint_high/mt6368_vmc | comentario; eint_high e pseudo-rail? confirmar |
| mmc2 | idem | mt6368_vmch_eint_high/mt6363_vio18 | provider ausente |
| ufshci | vemc | mt6363_vemc | PROVIDER AUSENTE |
| gpu | mali-supply | ? | nao identificado |
| smi | smi-supply | ? | nao identificado |
| cpufreq-hw | proc1..4-supply | ? (mt6363?) | nao identificado |
| sensors | pwm-supply | mt6368_vio28 | comentario |
Regra: supply so entra em codigo com consumidor disabled + provider
descrito + checker verde; flip de qualquer status e decisao separada.
