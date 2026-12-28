# MT6363 — mapa de consumidores dos 36 rails (rodin / MT6899, kernel 7.3)

NAO-FLASHABLE, HW=0. Sem push/flash/reboot/UFS, **sem ligar supply
algum**. Complementa `docs/power/mt6363-main-pmic.md` (fragmento) e
espelha `mt6368-rail-consumers.md`, mais estrito: aqui qualquer
`*-supply = <&mt6363_*>` em codigo DTS reprova no checker
`scripts/check-rodin-mt6363-rail-consumers.py`.

## Numeros (comentarios removidos antes de contar)

- Rails definidos em `mt6899-mt6363.dtsi` (`main-pmic@4`,
  `status="disabled"` sob `&spmi` disabled): **36**.
- Consumidores reais (`*-supply = <&mt6363_*>` fora de comentario):
  **0/36** — de proposito; ligar e lane separada.
- Consumidor futuro com evidencia vendor verbatim: **5** (APU
  vsram/vcore, fingerprint vufs18, UFS vcc, MMC2 vqmmc).
- Always-on do vendor derrubado sem consumidor nomeado: **21**
  (9 do `mt6363.dtsi` + 12 overrides do `mt6899.dts`; os outros
  2+2 always-on sao justamente vemc/vio18/vbuck2/vsram_apu, ja
  contados nos 5 futuros — 11+14=25, sem dupla contagem).
- Sem evidencia na arvore: **10**. Total 5+21+10=36.

## Risco no flip (mesmo do MT6368)

Hoje zero por construcao: sem driver SPMI/regulator MT6363 portado
e com `&spmi`/`&mt6363` disabled, nenhum rail registra no regulator
core. No flip com full constraints, o core desabilita rail sem
consumidor e sem always/boot-on que o bootloader deixou ligado —
com 36/36 sem consumidor isso pode derrubar rail de bloco nao
descrito (CPU/modem/RF pelo nome, sem prova). Nenhum flip antes de
consumidor real ou decisao registrada por rail (esta tabela) e
always-on so com prova medida, nunca "o vendor fazia".

## Mapa e decisao registrada por rail

| rail | evidencia | decision: token | nota |
|---|---|---|---|
| mt6363_vsram_apu | vendor mt6899.dts:14070 apu_top_3 vsram-supply; mt6899-apu.dtsi (comentario) | decision: future-consumer:apu-vsram | vapu e mt6368_vbuck2; nao ligar sem driver APU+regulator |
| mt6363_vbuck2 | vendor mt6899.dts:14070 apu_top_3 vcore-supply; mt6899-apu.dtsi (comentario) | decision: future-consumer:apu-vcore | idem vsram_apu |
| mt6363_vufs18 | vendor fingerprint.dtsi:15 vufs18-supply; mt6899-fingerprint.dtsi (comentario) | decision: future-consumer:fingerprint-vufs18 | NO ENROLL; fingerprint disabled |
| mt6363_vemc | vendor mt6899.dts:15806 ufshci vcc-supply; mt6899-storage.dtsi (comentario) | decision: future-consumer:ufs-vcc | UFS e boot storage; ultimo a ligar, se ligar |
| mt6363_vio18 | vendor cust_mt6899_msdc.dtsi:47 mmc2 vqmmc-supply; mt6899-storage.dtsi (comentario) | decision: future-consumer:mmc2-vqmmc | storage disabled |
| mt6363_vs2 | vendor mt6363.dtsi always-on removido; sem consumidor nomeado na arvore | decision: vendor-always-on-dropped | vendor nao e prova; reintroduzir exige lane+prova |
| mt6363_vs1 | vendor mt6363.dtsi always-on removido; sem consumidor nomeado na arvore | decision: vendor-always-on-dropped | vendor nao e prova; reintroduzir exige lane+prova |
| mt6363_vs3 | vendor mt6363.dtsi always-on removido; sem consumidor nomeado na arvore | decision: vendor-always-on-dropped | vendor nao e prova; reintroduzir exige lane+prova |
| mt6363_vtref18 | vendor mt6363.dtsi always-on removido; sem consumidor nomeado na arvore | decision: vendor-always-on-dropped | vendor nao e prova; reintroduzir exige lane+prova |
| mt6363_vaux18 | vendor mt6363.dtsi always-on removido; sem consumidor nomeado na arvore | decision: vendor-always-on-dropped | vendor nao e prova; reintroduzir exige lane+prova |
| mt6363_va15 | vendor mt6363.dtsi always-on removido; sem consumidor nomeado na arvore | decision: vendor-always-on-dropped | vendor nao e prova; reintroduzir exige lane+prova |
| mt6363_vio075 | vendor mt6363.dtsi always-on removido; sem consumidor nomeado na arvore | decision: vendor-always-on-dropped | vendor nao e prova; reintroduzir exige lane+prova |
| mt6363_va12_1 | vendor mt6363.dtsi always-on removido; sem consumidor nomeado na arvore | decision: vendor-always-on-dropped | vendor nao e prova; reintroduzir exige lane+prova |
| mt6363_va12_2 | vendor mt6363.dtsi always-on removido; sem consumidor nomeado na arvore | decision: vendor-always-on-dropped | vendor nao e prova; reintroduzir exige lane+prova |
| mt6363_vbuck1 | vendor mt6899.dts:18343-18399 always-on nao copiado; sem consumidor nomeado | decision: vendor-always-on-dropped | idem; nome do rail nao prova dono (ex. vsram_cpul) |
| mt6363_vbuck4 | vendor mt6899.dts:18343-18399 always-on nao copiado; sem consumidor nomeado | decision: vendor-always-on-dropped | idem; nome do rail nao prova dono (ex. vsram_cpul) |
| mt6363_vbuck5 | vendor mt6899.dts:18343-18399 always-on nao copiado; sem consumidor nomeado | decision: vendor-always-on-dropped | idem; nome do rail nao prova dono (ex. vsram_cpul) |
| mt6363_vbuck6 | vendor mt6899.dts:18343-18399 always-on nao copiado; sem consumidor nomeado | decision: vendor-always-on-dropped | idem; nome do rail nao prova dono (ex. vsram_cpul) |
| mt6363_vm18 | vendor mt6899.dts:18343-18399 always-on nao copiado; sem consumidor nomeado | decision: vendor-always-on-dropped | idem; nome do rail nao prova dono (ex. vsram_cpul) |
| mt6363_vufs12 | vendor mt6899.dts:18343-18399 always-on nao copiado; sem consumidor nomeado | decision: vendor-always-on-dropped | idem; nome do rail nao prova dono (ex. vsram_cpul) |
| mt6363_vcn15 | vendor mt6899.dts:18343-18399 always-on nao copiado; sem consumidor nomeado | decision: vendor-always-on-dropped | idem; nome do rail nao prova dono (ex. vsram_cpul) |
| mt6363_vrf12 | vendor mt6899.dts:18343-18399 always-on nao copiado; sem consumidor nomeado | decision: vendor-always-on-dropped | idem; nome do rail nao prova dono (ex. vsram_cpul) |
| mt6363_vsram_cpul | vendor mt6899.dts:18343-18399 always-on nao copiado; sem consumidor nomeado | decision: vendor-always-on-dropped | idem; nome do rail nao prova dono (ex. vsram_cpul) |
| mt6363_vsram_modem | vendor mt6899.dts:18343-18399 always-on nao copiado; sem consumidor nomeado | decision: vendor-always-on-dropped | idem; nome do rail nao prova dono (ex. vsram_cpul) |
| mt6363_vsram_digrf | vendor mt6899.dts:18343-18399 always-on nao copiado; sem consumidor nomeado | decision: vendor-always-on-dropped | idem; nome do rail nao prova dono (ex. vsram_cpul) |
| mt6363_vsram_mdfe | vendor mt6899.dts:18343-18399 always-on nao copiado; sem consumidor nomeado | decision: vendor-always-on-dropped | idem; nome do rail nao prova dono (ex. vsram_cpul) |
| mt6363_vbuck3 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | nao presumir dono pelo nome |
| mt6363_vbuck7 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | nao presumir dono pelo nome |
| mt6363_vsram_cpub | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | nao presumir dono pelo nome |
| mt6363_vsram_cpum | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | nao presumir dono pelo nome |
| mt6363_vcn13 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | nao presumir dono pelo nome |
| mt6363_vrf18 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | nao presumir dono pelo nome |
| mt6363_vrfio18 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | nao presumir dono pelo nome |
| mt6363_vrf13 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | nao presumir dono pelo nome |
| mt6363_vrf09 | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | nao presumir dono pelo nome |
| mt6363_isink_load | sem-evidencia-na-arvore | decision: keep-disabled-no-consumer | nao presumir dono pelo nome |

Contagem: future-consumer=5, vendor-always-on-dropped=21,
keep-disabled-no-consumer=10. O checker exige token exato por rail
(doc drift reprova), zero supply ligado, zero always/boot-on, zero
label pendurado e fragmento disabled. Ligar qualquer um dos 5
futuros exige: driver SPMI+regulator portado e medido na maquina de build local,
consumidor ainda disabled na ligacao, OK explicito do Deivison.
