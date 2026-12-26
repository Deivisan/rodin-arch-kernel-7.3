# Swarm w1-73-cam — câmera 7.3: contrato do grafo pipeline, B1–B6 abertos

**NAO-FLASHABLE, HW=0.** Lane `w1-73-cam`. Zero aparelho/flash/reboot/
UFS/DL0/carga/bind/captura/I2C; sem push nesta entrega (staging).
Complementa w4-73-cam (#196, desenho dos sensores `disabled`, B1
reconciliado não fechado) e w5-73-cam2 (matriz H1×H2 + ponte S1) sem
refazê-las: aqui o entregável é o **contrato do grafo pipeline 7.3
esperado** em `lab/swarm/w1-73-cam/pipeline.json` + checker
fail-closed `cam_check.py`. K05 não provado;
`camera_hardware_ready=false`, `pipeline_ready=false`.

## Grafo esperado (não verificado)

wide IMX882 (0x10, CSI2, afvdd, pai `null` por B1) · front OV20B
(0x10, CSI0, `i2c@11d10000`) · ultrawide SC820CS (0x36, CSI4,
`i2c@11b70000`) — todos `disabled`, chip-ID `null` (B5) — →
portas CSI esperadas não verificadas → **seninf/camsys/CCU mt6899
ausentes upstream (B4/B3)**, sem compatible/reg/clocks inventados.
VCM `mediatek,main_vcm` @0x0c é nó separado `disabled`. O
`/dev/video0=mtk-mml-m2m` medido no 6.6 (BBBB2, lane 23, sem
media/subdev) **não é pipeline de câmera** e não ganha aresta.
Nenhuma das 8 arestas é `verificada_hw`; binding de sensor não dá
pipeline.

## B1 segue aberto

H1 `i2c@11cb1000` (DTB arquivado, sem pareamento ao boot atual) ×
H2 `i2c@11f00000`/i2c3 (DT vivo RRR, VCM/NFC no bus, sem recibo
pareado): `b1.status=open`, `selected_parent=null`, pai do wide não
fixado. Fechamento só via S1 pareado + revisão humana em lane
própria (ponte em w5-73-cam2); fechar B1 não libera carga —
B2 (kit/CRC), B3 (CCD/CCU), B4 (upstream), B5 (chip-ID/timings) e
B6 (WL2866D compartilhado) seguem abertos e travam o que cada um
trava, registrado por bloqueador no JSON.

## Checker / validação

`cam_check.py` (stdlib, offline, rc0/rc2) impõe igualdade exata de
sensores/nós/arestas/proibidas: flashable/okay, pipeline/K05
prontos, seninf inventado, B1 fechado/pai fixado, chip-ID
inventado, aresta verificada, mml promovido a pipeline e
bloqueador fechado são REJECT (fixtures em `fixtures/`).
`python3 -B -m unittest tests.test_swarm_w1_73_cam -v` — ≥12
testes. Checker no contrato: rc0
`PIPELINE_CONTRATO_CONSISTENTE_B1_B6_ABERTOS` — contrato consistente
não é evidência de hardware nem autoriza carga/bind/captura.
