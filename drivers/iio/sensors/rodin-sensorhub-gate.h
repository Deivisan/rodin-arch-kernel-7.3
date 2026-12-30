/* SPDX-License-Identifier: GPL-2.0 */
#ifndef RODIN_SENSORHUB_GATE_H
#define RODIN_SENSORHUB_GATE_H

/*
 * Gate + parser fail-closed do sensorhub rodin/MT6899 (kernel 7.3,
 * lane 04-sensores rodada2). HW=0, NAO-FLASHABLE.
 *
 * Topologia provada (DTS vendor auditado, ver
 * arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi e
 * mt6899-sensors.dtsi): LSM6DSVQ (accel+gyro), QMC6308 (mag) e
 * TSL2522 (ALS) nao tem no I2C no AP; vivem atras do SCP, servidos
 * no vendor por sensorhub.ko + hf_manager.ko via tinysys IPI
 * (41 tipos hf, mapeamento tipo->id NAO auditado nesta arvore).
 *
 * Por isso os tipos abaixo sao um enum LOCAL desta camada, nunca
 * ids hf: inventar o mapeamento fingiria um contrato de firmware
 * que ninguem mediu. Sem SCP + tinysys-IPI + hf portados e
 * medidos, probe recusa (-ENODEV), ativacao recusa (-EPERM) e
 * leitura recusa (-EOPNOTSUPP). O parser existe para o formato de
 * amostra ser revisavel/testavel offline antes de existir
 * transporte; ele nao le hardware nenhum.
 */
#ifdef __KERNEL__
#include <linux/bits.h>
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
/* Tipos kernel no host (u8/u16/u32/s32/s64/u64). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int s32;
typedef long long s64;
typedef unsigned long long u64;
#ifndef BIT
#define BIT(nr) (1UL << (nr))
#endif
#endif

/* Flip exige SCP/IPI/hf medidos + OK do Deivison; checker pina 0. */
#define RODIN_SENSORHUB_HW_PROVEN 0

enum rodin_sensorhub_type {
	RODIN_SENSORHUB_ACCEL = 0,	/* LSM6DSVQ, 3 eixos */
	RODIN_SENSORHUB_GYRO,		/* LSM6DSVQ, 3 eixos */
	RODIN_SENSORHUB_MAG,		/* QMC6308, 3 eixos */
	RODIN_SENSORHUB_ALS,		/* TSL2522, 1 eixo */
	RODIN_SENSORHUB_TYPE_NR,
};

#define RODIN_SENSORHUB_CHAN(type)	(1U << (type))
#define RODIN_SENSORHUB_CHAN_VALID					\
	(RODIN_SENSORHUB_CHAN(RODIN_SENSORHUB_ACCEL) |			\
	 RODIN_SENSORHUB_CHAN(RODIN_SENSORHUB_GYRO) |			\
	 RODIN_SENSORHUB_CHAN(RODIN_SENSORHUB_MAG) |			\
	 RODIN_SENSORHUB_CHAN(RODIN_SENSORHUB_ALS))

/* Teto de sanidade do parser, nao datasheet: unidade e escala
 * reais so existem com o contrato hf medido. Fora disto e frame
 * corrompido/hostil, nao amostra.
 */
#define RODIN_SENSORHUB_VALUE_ABS_MAX	((int)BIT(20))
#define RODIN_SENSORHUB_ALS_MAX		((int)BIT(24))
#define RODIN_SENSORHUB_RATE_HZ_MAX	1000U
#define RODIN_SENSORHUB_AXES_MAX	3U
/* [type u8][axes u8][reservado u16=0][ts_ns s64 LE][s32 LE x axes] */
#define RODIN_SENSORHUB_HDR_LEN		12U
#define RODIN_SENSORHUB_FRAME_MAX					\
	(RODIN_SENSORHUB_HDR_LEN + RODIN_SENSORHUB_AXES_MAX * 4U)

struct rodin_sensorhub_sample {
	u8 type;
	u8 axes;
	s64 ts_ns;
	s32 value[RODIN_SENSORHUB_AXES_MAX];
};

#ifdef __KERNEL__
/* Superficie da camada (rodin-sensorhub.c), sem exportar:
 * prototipo aqui p/ -Wmissing-prototypes nao acusar simbolo
 * global orfao e o chamador futuro compilar contra o gate.
 */
int rodin_sensorhub_activate(enum rodin_sensorhub_type type,
			     unsigned int rate_hz);
int rodin_sensorhub_read(enum rodin_sensorhub_type type,
			 struct rodin_sensorhub_sample *out);
#endif

static inline unsigned int
rodin_sensorhub_axes_for(enum rodin_sensorhub_type type)
{
	switch (type) {
	case RODIN_SENSORHUB_ACCEL:
	case RODIN_SENSORHUB_GYRO:
	case RODIN_SENSORHUB_MAG:
		return 3U;
	case RODIN_SENSORHUB_ALS:
		return 1U;
	default:
		return 0U;
	}
}

/* Mascara de canais pedida no probe: vazia ou com bit fora dos
 * tipos conhecidos e erro de descricao, nao pedido parcial.
 */
static inline int rodin_sensorhub_gate_channels(u32 mask)
{
	if (!mask || (mask & ~RODIN_SENSORHUB_CHAN_VALID))
		return -EINVAL;
	return 0;
}

/*
 * Decisao de probe: forma DT fora do pin exato do binding
 * (compatible unico mediatek,mt6899-sensorhub, status disabled,
 * so compatible+status, zero filho; rodin_dt_shape_exact) e
 * estrangeira e recusa -EINVAL antes de qualquer canal/provider
 * ser creditado. Na forma exata, valida canais e recusa sempre:
 * enabled, has_scp e has_ipi sao reportados p/ log, mas nenhum
 * deles (nem todos juntos) autoriza probe enquanto HW_PROVEN
 * for 0: nao ha transporte tinysys-IPI nem contrato hf aqui.
 */
static inline int rodin_sensorhub_gate_probe(bool enabled, bool foreign,
					     bool has_scp, bool has_ipi,
					     u32 mask)
{
	int ret;

	if (foreign)
		return -EINVAL;
	ret = rodin_sensorhub_gate_channels(mask);
	if (ret)
		return ret;
	(void)enabled;
	(void)has_scp;
	(void)has_ipi;
#if RODIN_SENSORHUB_HW_PROVEN
	return 0;
#else
	return -ENODEV;
#endif
}

/* Ativar sensor = mandar IPI p/ SCP ligar a peca: proibido. */
static inline int
rodin_sensorhub_gate_activate(enum rodin_sensorhub_type type,
			      unsigned int rate_hz)
{
	if (!rodin_sensorhub_axes_for(type))
		return -EINVAL;
	if (!rate_hz || rate_hz > RODIN_SENSORHUB_RATE_HZ_MAX)
		return -EINVAL;
	return -EPERM;
}

/* Ler amostra sem transporte nao e "zero", e nao-suportado. */
static inline int
rodin_sensorhub_gate_read(enum rodin_sensorhub_type type,
			  struct rodin_sensorhub_sample *out)
{
	if (!out || !rodin_sensorhub_axes_for(type))
		return -EINVAL;
	return -EOPNOTSUPP;
}

static inline u32 rodin_sensorhub_get_le32(const u8 *p)
{
	return (u32)p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16) |
		((u32)p[3] << 24);
}

/* s32 LE sem cast u32->s32 implementation-defined p/ valores
 * negativos (frame hostil pode trazer qualquer padrao de bits).
 */
static inline s32 rodin_sensorhub_get_le32s(const u8 *p)
{
	u32 u = rodin_sensorhub_get_le32(p);

	return u <= 0x7fffffffU ? (s32)u : -1 - (s32)(~u);
}

/*
 * Parser de frame de amostra com limites duros. Sem cast
 * desalinhado (montagem byte a byte LE), sem escrita parcial:
 * *out so e tocado com o frame inteiro valido. prev_ts_ns e o ts
 * da amostra anterior aceita (0 = nenhuma); ts tem que ser > 0 e
 * estritamente crescente, senao e replay/frame fora de ordem.
 */
static inline int
rodin_sensorhub_parse_sample(const u8 *buf, size_t len, s64 prev_ts_ns,
			     struct rodin_sensorhub_sample *out)
{
	struct rodin_sensorhub_sample tmp = { 0 };
	unsigned int axes, i;
	u32 lo, hi;

	if (!buf || !out || prev_ts_ns < 0)
		return -EINVAL;
	if (len < RODIN_SENSORHUB_HDR_LEN || len > RODIN_SENSORHUB_FRAME_MAX)
		return -EINVAL;
	if (buf[2] || buf[3])	/* reservado tem que ser zero */
		return -EINVAL;
	axes = rodin_sensorhub_axes_for((enum rodin_sensorhub_type)buf[0]);
	if (!axes || buf[1] != axes)
		return -EINVAL;
	if (len != RODIN_SENSORHUB_HDR_LEN + axes * 4U)
		return -EINVAL;

	lo = rodin_sensorhub_get_le32(buf + 4);
	hi = rodin_sensorhub_get_le32(buf + 8);
	/* Bit de sinal do ts: rejeitar antes do cast u64->s64
	 * (implementation-defined); ts valido e < 2^63.
	 */
	if (hi & 0x80000000U)
		return -ERANGE;
	tmp.ts_ns = (s64)(((u64)hi << 32) | lo);
	if (tmp.ts_ns <= 0 || tmp.ts_ns <= prev_ts_ns)
		return -ERANGE;

	tmp.type = buf[0];
	tmp.axes = (u8)axes;
	for (i = 0; i < axes; i++) {
		s32 v = rodin_sensorhub_get_le32s(buf +
					      RODIN_SENSORHUB_HDR_LEN +
					      i * 4U);

		if (tmp.type == RODIN_SENSORHUB_ALS) {
			if (v < 0 || v > RODIN_SENSORHUB_ALS_MAX)
				return -ERANGE;
		} else if (v > RODIN_SENSORHUB_VALUE_ABS_MAX ||
			   v < -RODIN_SENSORHUB_VALUE_ABS_MAX) {
			return -ERANGE;
		}
		tmp.value[i] = v;
	}
	*out = tmp;
	return 0;
}

#endif /* RODIN_SENSORHUB_GATE_H */
