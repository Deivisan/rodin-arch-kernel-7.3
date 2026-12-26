# Metodologia 7.3
1. Beber do preservado: inventariar staging 7.3, deduplicar, importar por subsistema em lotes.
2. Subsistemas: boot/DT, clocks, pinctrl, IOMMU/SMI, display, GPU, touch, áudio, modem/CCCI, WiFi/BT, câmera, sensores, térmica/LVTS, charger, USB, UFS, suspend, OPP/cpufreq, NFC, fingerprint, GPS/connsys.
3. Cada lane: matriz gate×evidência, checker fail-closed ≥12 fixtures, doc, testes, vários commits, 1 PR.
4. Mini-build CI: dtc, checkpatch, py_compile, unit tests, QEMU smoke ≤60s; build de objeto único / módulo, não kernel full.
5. Placar separado offline vs HW; número só sobe com prova.
6. Gates G0-G5 antes de qualquer flash (OK Deivison).
