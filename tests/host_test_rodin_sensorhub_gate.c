/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Host test do gate/parser do sensorhub rodin (lane 04-sensores
 * rodada2). Compila sem kernel: cc -std=c11 -Wall -Wextra
 * -Werror -I drivers/iio/sensors -I include (este arquivo).
 * HW=0: nenhum acesso a hardware, so a logica pura do header.
 */
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include <rodin/failclosed_probe.h>

#include "rodin-sensorhub-gate.h"

static void put_le32(uint8_t *p, uint32_t v)
{
	p[0] = v & 0xff;
	p[1] = (v >> 8) & 0xff;
	p[2] = (v >> 16) & 0xff;
	p[3] = (v >> 24) & 0xff;
}

static size_t make_frame(uint8_t *buf, uint8_t type, uint8_t axes,
			 int64_t ts, const int32_t *vals)
{
	unsigned int i;

	memset(buf, 0, RODIN_SENSORHUB_FRAME_MAX);
	buf[0] = type;
	buf[1] = axes;
	put_le32(buf + 4, (uint32_t)ts);
	put_le32(buf + 8, (uint32_t)((uint64_t)ts >> 32));
	for (i = 0; i < axes; i++)
		put_le32(buf + RODIN_SENSORHUB_HDR_LEN + i * 4,
			 (uint32_t)vals[i]);
	return RODIN_SENSORHUB_HDR_LEN + axes * 4U;
}

int main(void)
{
	struct rodin_sensorhub_sample out;
	uint8_t buf[RODIN_SENSORHUB_FRAME_MAX];
	int32_t v3[3] = { 100, -200, RODIN_SENSORHUB_VALUE_ABS_MAX };
	int32_t v1[1] = { RODIN_SENSORHUB_ALS_MAX };
	size_t len;

	/* canais: mascara valida passa, vazia/estranha nao */
	assert(rodin_sensorhub_gate_channels(RODIN_SENSORHUB_CHAN_VALID) == 0);
	assert(rodin_sensorhub_gate_channels(
		       RODIN_SENSORHUB_CHAN(RODIN_SENSORHUB_ALS)) == 0);
	assert(rodin_sensorhub_gate_channels(0) == -EINVAL);
	assert(rodin_sensorhub_gate_channels(1U << 7) == -EINVAL);
	assert(rodin_sensorhub_gate_channels(
		       RODIN_SENSORHUB_CHAN_VALID | (1U << 31)) == -EINVAL);

	/* forma DT exata: so o pin inteiro passa; cada desvio cai */
	assert(rodin_dt_shape_exact(1, true, true, 0, 0));
	assert(!rodin_dt_shape_exact(0, true, true, 0, 0));
	assert(!rodin_dt_shape_exact(2, true, true, 0, 0));
	assert(!rodin_dt_shape_exact(1, false, true, 0, 0));
	assert(!rodin_dt_shape_exact(1, true, false, 0, 0));
	assert(!rodin_dt_shape_exact(1, true, true, 1, 0));
	assert(!rodin_dt_shape_exact(1, true, true, 0, 1));

	/* probe recusa sempre, mesmo tudo presente */
	assert(rodin_sensorhub_gate_probe(false, false, false, false,
					  RODIN_SENSORHUB_CHAN_VALID) ==
	       -ENODEV);
	assert(rodin_sensorhub_gate_probe(true, false, true, true,
					  RODIN_SENSORHUB_CHAN_VALID) ==
	       -ENODEV);
	assert(rodin_sensorhub_gate_probe(true, false, true, true, 0) ==
	       -EINVAL);
	/* estrangeiro: -EINVAL antes de canal/provider, sem DEFER */
	assert(rodin_sensorhub_gate_probe(true, true, true, true,
					  RODIN_SENSORHUB_CHAN_VALID) ==
	       -EINVAL);
	assert(rodin_sensorhub_gate_probe(false, true, false, false, 0) ==
	       -EINVAL);

	/* esqueleto orfao: mesma forma, decide com foreign */
	assert(rodin_sensors_probe_decide(false, false, false, false) ==
	       -ENODEV);
	assert(rodin_sensors_probe_decide(true, false, true, true) ==
	       -ENODEV);
	assert(rodin_sensors_probe_decide(true, true, true, true) ==
	       -EINVAL);

	/* ativacao: valido -EPERM, invalido -EINVAL */
	assert(rodin_sensorhub_gate_activate(RODIN_SENSORHUB_ACCEL, 100) ==
	       -EPERM);
	assert(rodin_sensorhub_gate_activate(RODIN_SENSORHUB_ALS,
					     RODIN_SENSORHUB_RATE_HZ_MAX) ==
	       -EPERM);
	assert(rodin_sensorhub_gate_activate(RODIN_SENSORHUB_ACCEL, 0) ==
	       -EINVAL);
	assert(rodin_sensorhub_gate_activate(RODIN_SENSORHUB_ACCEL,
					     RODIN_SENSORHUB_RATE_HZ_MAX + 1) ==
	       -EINVAL);
	assert(rodin_sensorhub_gate_activate(
		       (enum rodin_sensorhub_type)RODIN_SENSORHUB_TYPE_NR,
		       100) == -EINVAL);

	/* leitura: valido -EOPNOTSUPP, invalido -EINVAL */
	assert(rodin_sensorhub_gate_read(RODIN_SENSORHUB_GYRO, &out) ==
	       -EOPNOTSUPP);
	assert(rodin_sensorhub_gate_read(RODIN_SENSORHUB_GYRO, NULL) ==
	       -EINVAL);
	assert(rodin_sensorhub_gate_read(
		       (enum rodin_sensorhub_type)99, &out) == -EINVAL);

	/* parser: frame accel valido no teto, commit inteiro */
	len = make_frame(buf, RODIN_SENSORHUB_ACCEL, 3, 1000, v3);
	memset(&out, 0x5a, sizeof(out));
	assert(rodin_sensorhub_parse_sample(buf, len, 0, &out) == 0);
	assert(out.type == RODIN_SENSORHUB_ACCEL && out.axes == 3);
	assert(out.ts_ns == 1000 && out.value[0] == 100 &&
	       out.value[1] == -200 &&
	       out.value[2] == RODIN_SENSORHUB_VALUE_ABS_MAX);

	/* ALS 1 eixo no teto; ts crescente obrigatorio */
	len = make_frame(buf, RODIN_SENSORHUB_ALS, 1, 2000, v1);
	assert(rodin_sensorhub_parse_sample(buf, len, 1000, &out) == 0);
	assert(out.axes == 1 && out.value[0] == RODIN_SENSORHUB_ALS_MAX);
	assert(rodin_sensorhub_parse_sample(buf, len, 2000, &out) == -ERANGE);
	assert(rodin_sensorhub_parse_sample(buf, len, 3000, &out) == -ERANGE);

	/* limites: truncado, lixo no fim, reservado, axes errado */
	assert(rodin_sensorhub_parse_sample(buf, len - 1, 0, &out) == -EINVAL);
	assert(rodin_sensorhub_parse_sample(buf, len + 1, 0, &out) == -EINVAL);
	assert(rodin_sensorhub_parse_sample(buf, 0, 0, &out) == -EINVAL);
	assert(rodin_sensorhub_parse_sample(NULL, len, 0, &out) == -EINVAL);
	assert(rodin_sensorhub_parse_sample(buf, len, -1, &out) == -EINVAL);
	buf[2] = 1;
	assert(rodin_sensorhub_parse_sample(buf, len, 0, &out) == -EINVAL);
	buf[2] = 0;
	len = make_frame(buf, RODIN_SENSORHUB_MAG, 1, 5000, v1);
	assert(rodin_sensorhub_parse_sample(buf, len, 0, &out) == -EINVAL);
	len = make_frame(buf, 99, 3, 5000, v3);
	assert(rodin_sensorhub_parse_sample(buf, len, 0, &out) == -EINVAL);

	/* valor fora do teto e ALS negativo: -ERANGE, sem escrita */
	v3[0] = RODIN_SENSORHUB_VALUE_ABS_MAX + 1;
	len = make_frame(buf, RODIN_SENSORHUB_GYRO, 3, 6000, v3);
	memset(&out, 0x5a, sizeof(out));
	assert(rodin_sensorhub_parse_sample(buf, len, 0, &out) == -ERANGE);
	assert(out.type == 0x5a && out.ts_ns == 0x5a5a5a5a5a5a5a5aLL);
	v1[0] = -1;
	len = make_frame(buf, RODIN_SENSORHUB_ALS, 1, 7000, v1);
	assert(rodin_sensorhub_parse_sample(buf, len, 0, &out) == -ERANGE);

	/* ts zero/negativo reprova */
	v1[0] = 10;
	len = make_frame(buf, RODIN_SENSORHUB_ALS, 1, 0, v1);
	assert(rodin_sensorhub_parse_sample(buf, len, 0, &out) == -ERANGE);
	len = make_frame(buf, RODIN_SENSORHUB_ALS, 1, -5, v1);
	assert(rodin_sensorhub_parse_sample(buf, len, 0, &out) == -ERANGE);

	/* tipo negativo (cast hostil) nao vira canal valido */
	assert(rodin_sensorhub_gate_activate(
		       (enum rodin_sensorhub_type)-1, 100) == -EINVAL);
	assert(rodin_sensorhub_gate_read(
		       (enum rodin_sensorhub_type)-1, &out) == -EINVAL);

	puts("host_test_rodin_sensorhub_gate: PASS");
	return 0;
}
