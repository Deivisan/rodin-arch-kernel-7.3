# w10-73-icc10

Desenho de votos de banda interconnect (icc_get/set_bw/enable/disable/
put) p/ camera/display/gpu/ufs. NAO-FLASHABLE, HW=0, authorizes=false,
IOMMU sem ITS. avg/peak/capacity null sem fonte. Uso:
`python3 icc10_checker.py fixtures/pass-minimo-votos-null.json`
(rc 0 pass, 1 fail, 2 uso). Fixtures sinteticas via
`icc10_gen_fixtures.py`, nao sao fato do MT6899.
