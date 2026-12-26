# Orch3/5 display/touch — local, sem push
Worktree: ~/workspace/kernel/orch73/orch3-display-touch branch orch3-display-touch-local base consolidada e2325e3, sparse, limpa.
8 lanes staging isolado em orch3-lanes/01..08. NAO-FLASHABLE HW=0, tudo disabled, 1 okay uart0.
1 display-panel: ja inline rodin.dts:178-263 dsi+panel1/2 disabled, dtc PASS DTB48865, checker 16/16.
2 DSI driver: fail-closed, 3 bugs corrigidos staging (base reg, export, select), teste 47 PASS. Gap label DPHY 0121 vs consolidado.
3 MIPI: fail-closed 13/13, gaps PLL orfao Makefile, SSC/impedancia, rate teto.
4 Goodix: storm 16/64 latch5, sim 9/9+7/7, gaps oscilacao valid, race rearm/suspend.
5 FocalTech: nao reivindica xiaomi,touch-spi, 28 testes, gap chip-id dual-source alto.
6 pinmux/EINT: double-claim0, 9/9, gaps display pinmux/bias/eint phandle.
7 defconfig: fragmento corrigido 9 simbolos staging, conflito TOUCHSCREEN_GOODIX=y legado.
8 checker: PASS consolidado, 17/17 negativos.
Integracao: aplicar staging 02+07+checkers na branch unica apos revisao; nao flip okay sem providers+prova+OK Deivison.
