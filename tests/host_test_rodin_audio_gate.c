/* SPDX-License-Identifier: GPL-2.0-only */
/* Host test: audio gate fail-closed, enumeracao sem playback. */
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "rodin-mt6368-aw882xx.h"
#include "rodin-mt6899-mt6363.h"

int main(void)
{
	struct rodin_audio_part_facts full = {
		.part = RODIN_AUDIO_PART_AW882XX_AMP,
		.node_enabled = true,
		.has_provider = true,
		.has_reg = true,
		.has_supply = true,
	};
	struct rodin_audio_part_facts empty = { 0 };
	struct rodin_audio_probe_facts mfull = {
		.node_enabled = true,
		.has_provider = true,
		.has_reg = true,
		.has_clocks = true,
	};
	unsigned int i;
	int n;

	/* Enumeracao pura: 5 entradas, compatibles do HEAD, sem HW. */
	n = rodin_audio_enumerate(NULL, 0);
	assert(n == 5);
	for (i = 0; i < RODIN_AUDIO_ENUM_COUNT; i++) {
		const struct rodin_audio_enum_entry *e =
			rodin_audio_enum_entry(i);

		assert(e && e->compatible && e->compatible[0]);
		assert(!e->may_playback && !e->may_power);
	}
	assert(rodin_audio_enum_entry(RODIN_AUDIO_ENUM_COUNT) == NULL);
	assert(rodin_audio_enumerate(&full, 1) == -EPERM);
	assert(rodin_audio_enumerate(&full, 0) == 5);

	/* Playback/capture/amp: -EPERM mesmo com fatos completos. */
	assert(rodin_audio_gate(RODIN_AUDIO_OP_PLAYBACK, &full) == -EPERM);
	assert(rodin_audio_gate(RODIN_AUDIO_OP_CAPTURE, &full) == -EPERM);
	assert(rodin_audio_gate(RODIN_AUDIO_OP_AMP_ENABLE, &full) == -EPERM);
	assert(rodin_audio_gate(RODIN_AUDIO_OP_PLAYBACK, NULL) == -EPERM);
	/* DAPM/power/clock/regulator/link: nunca sucesso. */
	assert(rodin_audio_gate(RODIN_AUDIO_OP_DAPM_POWER, &full) ==
	       -EOPNOTSUPP);
	assert(rodin_audio_gate(RODIN_AUDIO_OP_CLOCK_ENABLE, &full) ==
	       -EOPNOTSUPP);
	assert(rodin_audio_gate(RODIN_AUDIO_OP_REGULATOR_ENABLE, &full) ==
	       -EOPNOTSUPP);
	assert(rodin_audio_gate(RODIN_AUDIO_OP_LINK_REGISTER, &full) ==
	       -EOPNOTSUPP);
	assert(rodin_audio_gate(RODIN_AUDIO_OP_DAPM_POWER, &empty) ==
	       -ENODEV);
	assert(rodin_audio_gate(RODIN_AUDIO_OP_PROBE, &full) ==
	       -EOPNOTSUPP);
	assert(rodin_audio_gate(RODIN_AUDIO_OP_PROBE, &empty) == -ENODEV);
	assert(rodin_audio_gate((enum rodin_audio_op)99, &full) == -ENODEV);
	assert(!rodin_audio_part_may_register(&full));
	assert(!rodin_audio_may_playback(&full));

	/* dai-link/routing presente = tentativa de armar: -EPERM. */
	full.has_dai_link = true;
	assert(rodin_audio_part_decision(&full) == -EPERM);
	full.has_dai_link = false;
	full.has_audio_routing = true;
	assert(rodin_audio_gate(RODIN_AUDIO_OP_PROBE, &full) == -EPERM);
	full.has_audio_routing = false;

	/* Machine: mesma politica, sem caminho de sucesso. */
	assert(rodin_audio_probe_decision(&mfull) == -EOPNOTSUPP);
	assert(rodin_audio_machine_gate(RODIN_AUDIO_OP_PLAYBACK, &mfull) ==
	       -EPERM);
	assert(rodin_audio_machine_gate(RODIN_AUDIO_OP_DAPM_POWER, &mfull) ==
	       -EOPNOTSUPP);
	mfull.has_dai_link = true;
	assert(rodin_audio_probe_decision(&mfull) == -EPERM);
	assert(!rodin_audio_may_register(&mfull));

	/* Arming domina disabled/parte invalida/op desconhecida:
	 * dai-link em no disabled continua tentativa de armar
	 * playback (-EPERM), nao "sem device" (-ENODEV). */
	empty.has_dai_link = true;
	assert(rodin_audio_part_decision(&empty) == -EPERM);
	assert(rodin_audio_gate(RODIN_AUDIO_OP_PROBE, &empty) == -EPERM);
	assert(rodin_audio_gate((enum rodin_audio_op)99, &empty) ==
	       -EPERM);
	empty.has_dai_link = false;
	empty.has_audio_routing = true;
	assert(rodin_audio_part_decision(&empty) == -EPERM);
	empty.has_audio_routing = false;
	full.part = (enum rodin_audio_part)99;
	full.has_dai_link = true;
	assert(rodin_audio_part_decision(&full) == -EPERM);
	mfull.node_enabled = false;
	assert(rodin_audio_probe_decision(&mfull) == -EPERM);
	assert(rodin_audio_machine_gate(RODIN_AUDIO_OP_PROBE,
					&mfull) == -EPERM);

	printf("host_test_rodin_audio_gate OK: enum=5 playback=-EPERM "
	       "dapm=-EOPNOTSUPP probe<0\n");
	return 0;
}
