/* PROPOSTA staging NAO-FLASHABLE HW=0 - nao incluir sem
 * BUS_PROT_BLOCK_EMI_NEMI/SEMI + access-controllers + prova HW.
 * Fonte vendor sha256=596fc7df16012a35a58ccfb9c2d0fdd9ae290ba01db782f918d5aafc820b5a66 */
	/* spm md (3 steps) */
	.bp_cfg = {
		BUS_PROT_WR(INFRA, BIT(29) | BIT(30), 0x24, 0x28, 0x2c), /* vendor L202 en=0x20 */
		/* BLOCKER EMI emi-nemicfg-ao-mem-prot-reg-bus base=0x10270000: BUS_PROT_WR(EMI_?, BIT(6) | BIT(7), 0x84, 0x88, 0x8c) vendor L204 */
		/* BLOCKER EMI emi-semicfg-ao-mem-prot-reg-bus base=0x1030e000: BUS_PROT_WR(EMI_?, BIT(6) | BIT(7), 0x84, 0x88, 0x8c) vendor L206 */
	},
	/* spm conn (4 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(25), 0x4, 0x8, 0xc), /* vendor L215 en=0x0 */
		BUS_PROT_WR_IGN(INFRA, BIT(1), 0x1c4, 0x1c8, 0x1cc), /* vendor L217 en=0x1c0 */
		BUS_PROT_WR_IGN(INFRA, BIT(26), 0x4, 0x8, 0xc), /* vendor L219 en=0x0 */
		BUS_PROT_WR_IGN(INFRA, BIT(0), 0x1c4, 0x1c8, 0x1cc), /* vendor L221 en=0x1c0 */
	},
	/* spm peri-usb0 (1 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(9), 0xe4, 0xe8, 0xec), /* vendor L232 en=0xe0 */
	},
	/* spm peri-audio (1 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(6), 0xe4, 0xe8, 0xec), /* vendor L244 en=0xe0 */
	},
	/* spm adsp-top-dormant (3 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(VLP, BIT(14) | BIT(16) | BIT(18), 0x214, 0x218, 0x220), /* vendor L255 en=0x210 */
		BUS_PROT_WR_IGN(VLP, BIT(25), 0x214, 0x218, 0x220), /* vendor L257 en=0x210 */
		BUS_PROT_WR_IGN(VLP, BIT(14) | BIT(20), 0x234, 0x238, 0x240), /* vendor L259 en=0x230 */
	},
	/* spm adsp-infra (7 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(15), 0x804, 0x808, 0x80c), /* vendor L269 en=0x800 */
		BUS_PROT_WR_IGN(VLP, BIT(14) | BIT(16) | BIT(18) | BIT(23), 0x214, 0x218, 0x220), /* vendor L271 en=0x210 */
		BUS_PROT_WR_IGN(VLP, BIT(16), 0x234, 0x238, 0x240), /* vendor L273 en=0x230 */
		BUS_PROT_WR_IGN(VLP, BIT(25), 0x214, 0x218, 0x220), /* vendor L275 en=0x210 */
		BUS_PROT_WR_IGN(VLP, BIT(14) | BIT(17), 0x234, 0x238, 0x240), /* vendor L277 en=0x230 */
		BUS_PROT_WR_IGN(VLP, BIT(21) | BIT(22), 0x214, 0x218, 0x220), /* vendor L279 en=0x210 */
		BUS_PROT_WR_IGN(VLP, BIT(18) | BIT(21) | BIT(22), 0x234, 0x238, 0x240), /* vendor L281 en=0x230 */
	},
	/* spm adsp-ao (7 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(VLP, BIT(16) | BIT(24), 0x234, 0x238, 0x240), /* vendor L291 en=0x230 */
		BUS_PROT_WR_IGN(VLP, BIT(23), 0x214, 0x218, 0x220), /* vendor L293 en=0x210 */
		BUS_PROT_WR_IGN(VLP, BIT(17), 0x234, 0x238, 0x240), /* vendor L295 en=0x230 */
		BUS_PROT_WR_IGN(VLP, BIT(21) | BIT(22), 0x214, 0x218, 0x220), /* vendor L297 en=0x210 */
		BUS_PROT_WR_IGN(VLP, BIT(18) | BIT(20) | BIT(21) | BIT(22), 0x234, 0x238, 0x240), /* vendor L299 en=0x230 */
		BUS_PROT_WR_IGN(VLP, BIT(23) | BIT(25), 0x234, 0x238, 0x240), /* vendor L301 en=0x230 */
		BUS_PROT_WR_IGN(INFRA, BIT(20) | BIT(21), 0x804, 0x808, 0x80c), /* vendor L303 en=0x800 */
	},
	/* hfrp isp-traw (2 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(7), 0x224, 0x228, 0x22c), /* vendor L333 en=0x220 */
		BUS_PROT_WR_IGN(INFRA, BIT(14), 0x224, 0x228, 0x22c), /* vendor L335 en=0x220 */
	},
	/* hfrp isp-dip1 (2 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(2), 0x224, 0x228, 0x22c), /* vendor L346 en=0x220 */
		BUS_PROT_WR_IGN(INFRA, BIT(3), 0x224, 0x228, 0x22c), /* vendor L348 en=0x220 */
	},
	/* hfrp isp-main (4 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(3), 0x1e4, 0x1e8, 0x1ec), /* vendor L360 en=0x1e0 */
		BUS_PROT_WR_IGN(INFRA, BIT(5), 0x1e4, 0x1e8, 0x1ec), /* vendor L362 en=0x1e0 */
		BUS_PROT_WR_IGN(INFRA, BIT(0), 0x224, 0x228, 0x22c), /* vendor L364 en=0x220 */
		BUS_PROT_WR_IGN(INFRA, BIT(1), 0x224, 0x228, 0x22c), /* vendor L366 en=0x220 */
	},
/* hfrp isp-vcore: vendor sem bp_table (HWV/sem protecao) - bp_cfg vazio e o dado real */
/* hfrp vde0: vendor sem bp_table (HWV/sem protecao) - bp_cfg vazio e o dado real */
/* hfrp vde1: vendor sem bp_table (HWV/sem protecao) - bp_cfg vazio e o dado real */
/* hfrp ven0: vendor sem bp_table (HWV/sem protecao) - bp_cfg vazio e o dado real */
/* hfrp ven1: vendor sem bp_table (HWV/sem protecao) - bp_cfg vazio e o dado real */
	/* hfrp cam-mraw (2 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(7), 0x1e4, 0x1e8, 0x1ec), /* vendor L444 en=0x1e0 */
		BUS_PROT_WR_IGN(INFRA, BIT(26), 0x1e4, 0x1e8, 0x1ec), /* vendor L446 en=0x1e0 */
	},
	/* hfrp cam-suba (2 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(9), 0x224, 0x228, 0x22c), /* vendor L459 en=0x220 */
		BUS_PROT_WR_IGN(INFRA, BIT(6), 0x224, 0x228, 0x22c), /* vendor L461 en=0x220 */
	},
	/* hfrp cam-subb (2 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(9), 0x1e4, 0x1e8, 0x1ec), /* vendor L474 en=0x1e0 */
		BUS_PROT_WR_IGN(INFRA, BIT(8), 0x224, 0x228, 0x22c), /* vendor L476 en=0x220 */
	},
	/* hfrp cam-subc (2 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(11), 0x224, 0x228, 0x22c), /* vendor L489 en=0x220 */
		BUS_PROT_WR_IGN(INFRA, BIT(10), 0x224, 0x228, 0x22c), /* vendor L491 en=0x220 */
	},
	/* hfrp cam-main (2 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(16), 0x1e4, 0x1e8, 0x1ec), /* vendor L504 en=0x1e0 */
		BUS_PROT_WR_IGN(INFRA, BIT(4), 0x224, 0x228, 0x22c), /* vendor L506 en=0x220 */
	},
/* hfrp cam-vcore: vendor sem bp_table (HWV/sem protecao) - bp_cfg vazio e o dado real */
	/* hfrp cam-ccu (2 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(9) | BIT(10), 0x264, 0x268, 0x26c), /* vendor L532 en=0x260 */
		BUS_PROT_WR_IGN(INFRA, BIT(8) | BIT(11), 0x264, 0x268, 0x26c), /* vendor L534 en=0x260 */
	},
/* hfrp cam-ccu-ao: vendor sem bp_table (HWV/sem protecao) - bp_cfg vazio e o dado real */
	/* hfrp disp-vcore (7 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(23) | BIT(25) | BIT(27) | BIT(29), 0x204, 0x208, 0x20c), /* vendor L548 en=0x200 */
		BUS_PROT_WR_IGN(INFRA, BIT(16) | BIT(17), 0x224, 0x228, 0x22c), /* vendor L550 en=0x220 */
		BUS_PROT_WR_IGN(INFRA, BIT(22) | BIT(23) | BIT(24) | BIT(25) | BIT(26) | BIT(27), 0x2a4, 0x2a8, 0x2ac), /* vendor L552 en=0x2a0 */
		BUS_PROT_WR_IGN(INFRA, BIT(2) | BIT(10) | BIT(12) | BIT(13) | BIT(20) | BIT(22), 0x204, 0x208, 0x20c), /* vendor L554 en=0x200 */
		BUS_PROT_WR_IGN(INFRA, BIT(1), 0x1e4, 0x1e8, 0x1ec), /* vendor L556 en=0x1e0 */
		BUS_PROT_WR_IGN(INFRA, BIT(1) | BIT(3) | BIT(11), 0x204, 0x208, 0x20c), /* vendor L558 en=0x200 */
		BUS_PROT_WR_IGN(INFRA, BIT(13) | BIT(27), 0x224, 0x228, 0x22c), /* vendor L560 en=0x220 */
	},
	/* hfrp mml0-shutdown (3 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(0), 0x204, 0x208, 0x20c), /* vendor L573 en=0x200 */
		BUS_PROT_WR_IGN(INFRA, BIT(31), 0x224, 0x228, 0x22c), /* vendor L575 en=0x220 */
		BUS_PROT_WR_IGN(INFRA, BIT(16) | BIT(17), 0x2a4, 0x2a8, 0x2ac), /* vendor L577 en=0x2a0 */
	},
	/* hfrp mml1-shutdown (2 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(29) | BIT(30), 0x224, 0x228, 0x22c), /* vendor L591 en=0x220 */
		BUS_PROT_WR_IGN(INFRA, BIT(18) | BIT(19), 0x2a4, 0x2a8, 0x2ac), /* vendor L593 en=0x2a0 */
	},
	/* hfrp dis0-shutdown (2 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(18) | BIT(21), 0x204, 0x208, 0x20c), /* vendor L607 en=0x200 */
		BUS_PROT_WR_IGN(INFRA, BIT(20) | BIT(21), 0x2a4, 0x2a8, 0x2ac), /* vendor L609 en=0x2a0 */
	},
/* hfrp dis1-shutdown: vendor sem bp_table (HWV/sem protecao) - bp_cfg vazio e o dado real */
	/* hfrp ovl0-shutdown (2 steps) */
	.bp_cfg = {
		BUS_PROT_WR_IGN(INFRA, BIT(20) | BIT(21) | BIT(22) | BIT(23) | BIT(24) | BIT(25) | BIT(26) | BIT(28), 0x224, 0x228, 0x22c), /* vendor L636 en=0x220 */
		BUS_PROT_WR_IGN(INFRA, BIT(0) | BIT(1) | BIT(2) | BIT(3) | BIT(4) | BIT(5) | BIT(6) | BIT(7), 0x2a4, 0x2a8, 0x2ac), /* vendor L638 en=0x2a0 */
	},
/* hfrp mm-infra: vendor sem bp_table (HWV/sem protecao) - bp_cfg vazio e o dado real */
/* hfrp dp-tx: vendor sem bp_table (HWV/sem protecao) - bp_cfg vazio e o dado real */
/* hfrp csi-rx: vendor sem bp_table (HWV/sem protecao) - bp_cfg vazio e o dado real */
