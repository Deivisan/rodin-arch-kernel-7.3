/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 LVTS (rodin) -- calibration proof gate,
 * fail-closed.
 *
 * NAO-FLASHABLE, HW=0, node disabled, no cell credited.
 *
 * Proven shape only (docs/real/lvts39-evidencia-vendor.md at
 * 5579580): 9 cells lvts_e_data1..9, lengths
 * 52/8/4/12/20/4/4/8/4 bytes = 116 bytes / 29 words,
 * provider mediatek,devinfo, all-zero set triggers the
 * vendor default-coefficient fallback.  No coefficient
 * value, field layout, sign, unit, valid range, register or
 * temperature formula is proven in the tree, so none is
 * hardcoded or invented here.
 *
 * Gaps this closes over the lab shape check
 * (lab/lvts39-calib): that check rejects only a globally
 * all-zero set, so one nonzero word passes with the other
 * eight cells zero, and it accepts words of any magnitude
 * because no range is ever consulted.  A calibration set
 * is therefore accepted as *structurally proven* here only
 * when every cell is individually present (not all-zero,
 * not all-ones saturated, and -- for a multi-word cell --
 * not a constant fill: one word repeated across the whole
 * cell is the same missing-data pattern as all-zero or
 * all-ones with a different value, e.g. an unprogrammed
 * or read-failed efuse returning a test pattern), the
 * whole 29-word set is not a binary pattern (at most two
 * distinct words, e.g. alternating test values: per-cell
 * presence alone passes that, since no multi-word cell
 * is constant), the fallback state is known
 * and inactive, the provider binding is proven, and every
 * word lies inside a caller-supplied proven range table.
 * Absence of any of that proof is an error, never a
 * default: unknown fallback is not "inactive", a missing
 * range table is not "any value", and a range reaching
 * a sentinel (0 or all-ones) proves nothing: it would
 * admit a missing/saturated word as a coefficient.
 *
 * A word duplicated across two different cells is the
 * same aliasing one step further: two sensors/cells
 * sharing one coefficient word is copied or aliased
 * efuse data, even when the value lies inside its proven
 * ranges, the set carries many distinct words and no
 * cell is constant (so per-cell presence and the binary
 * pattern check both pass it).  A repeat inside one cell
 * is not rejected here: the field layout is unproven,
 * and constant fill already covers a cell carrying no
 * data.  Likewise a single sentinel word (0 or all-ones)
 * anywhere is missing/saturated data even when its cell
 * stays live via its other words and a range table
 * exists: it is -ENODATA, never a coefficient that
 * merely falls outside a range.  And a degenerate range
 * (min == max) proves nothing: it restates the word
 * instead of bounding it, so it is rejected like an
 * inverted range.  No coefficient value, duplicate
 * allowance or range width is invented here.
 *
 * Even a structurally proven set does not enable anything:
 * the enable gate and coefficient extraction always return
 * -ENODEV, because layout/conversion/HW validation do not
 * exist yet.  Adding a success path is a new reviewed
 * change requiring HW proof and Deivison's explicit OK.
 */
#ifndef MT6899_LVTS_CALIB_H
#define MT6899_LVTS_CALIB_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
typedef u32 mt6899_lvts_calib_u32;
#else
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
typedef uint32_t mt6899_lvts_calib_u32;
#endif

#define MT6899_LVTS_CALIB_NUM_CELLS 9U
#define MT6899_LVTS_CALIB_NUM_WORDS 29U
#define MT6899_LVTS_CALIB_TOTAL_BYTES 116U

/* Exact per-cell lengths described in the archived DTBs. */
static const mt6899_lvts_calib_u32
mt6899_lvts_calib_cell_lengths[MT6899_LVTS_CALIB_NUM_CELLS] = {
	52U, 8U, 4U, 12U, 20U, 4U, 4U, 8U, 4U,
};

/*
 * No separate word-offset table: offsets are derived below
 * by accumulating the exact cell lengths, so the length and
 * offset views of the layout cannot drift apart (a drifted
 * offset silently assigns coefficient words to the wrong
 * cell's presence check).
 */

/*
 * Proven valid range for one opaque calibration word.
 * The table is evidence supplied by a future reviewed
 * change; this header deliberately contains no instance
 * of it, because no range is proven today.
 */
struct mt6899_lvts_calib_range {
	mt6899_lvts_calib_u32 min;
	mt6899_lvts_calib_u32 max;
};

struct mt6899_lvts_calib_proof {
	/* Fallback state was actually observed, not assumed. */
	bool fallback_known;
	/* Vendor default-coefficient fallback is active. */
	bool fallback_active;
	/* mediatek,devinfo provider binding is proven. */
	bool provider_proven;
	/* One proven range per word; NULL means unproven. */
	const struct mt6899_lvts_calib_range *ranges;
	unsigned int num_ranges;
};

/*
 * Validate a calibration set as structurally proven.
 *
 * 0:        shape, per-cell presence, fallback, provider
 *           and every word's proven range all check out.
 *           This is NOT permission to enable the sensor,
 *           extract a coefficient or report a temperature.
 * -EINVAL:  NULL input, a cell length other than the exact
 *           described length (short/long/redistributed),
 *           an inverted, degenerate (min == max) or
 *           sentinel-inclusive range.
 * -ENODATA: proof missing -- fallback state unknown or
 *           active, provider unproven, a cell all-zero,
 *           all-ones or (multi-word) constant-filled, a
 *           binary-pattern set (at most two distinct
 *           words across all 29), a word duplicated
 *           across two different cells, a single
 *           sentinel word (0 or all-ones), or no
 *           complete range table.
 * -ERANGE:  a word outside its proven range.  It is never
 *           clamped, wrapped or replaced by a default.
 */
static inline int
mt6899_lvts_calib_validate_proof(
		const mt6899_lvts_calib_u32 *lengths,
		const mt6899_lvts_calib_u32 *words,
		const struct mt6899_lvts_calib_proof *proof)
{
	unsigned int cell, i;

	if (!lengths || !words || !proof)
		return -EINVAL;
	for (cell = 0; cell < MT6899_LVTS_CALIB_NUM_CELLS; cell++) {
		if (lengths[cell] !=
		    mt6899_lvts_calib_cell_lengths[cell])
			return -EINVAL;
	}
	if (!proof->fallback_known || proof->fallback_active)
		return -ENODATA;
	if (!proof->provider_proven)
		return -ENODATA;

	/* Each cell must individually carry data. */
	{
		unsigned int first = 0;

		for (cell = 0; cell < MT6899_LVTS_CALIB_NUM_CELLS;
		     cell++) {
			unsigned int count =
				mt6899_lvts_calib_cell_lengths[cell] / 4U;
			bool any_nonzero = false;
			bool any_not_ones = false;
			bool any_different = false;

			for (i = 0; i < count; i++) {
				any_nonzero = any_nonzero ||
					words[first + i] != 0U;
				any_not_ones = any_not_ones ||
					words[first + i] != 0xffffffffU;
				any_different = any_different ||
					words[first + i] != words[first];
			}
			if (!any_nonzero || !any_not_ones)
				return -ENODATA;
			/*
			 * Constant fill in a multi-word cell is
			 * missing data, not calibration, whatever
			 * the repeated value: it passed before
			 * whenever the value lay inside the
			 * proven ranges.  A single-word cell is
			 * trivially constant and stays governed
			 * by the sentinel/range checks alone.
			 */
			if (count > 1U && !any_different)
				return -ENODATA;
			first += count;
		}
		/* Lengths must tile exactly the 29 words / 116 B. */
		if (first != MT6899_LVTS_CALIB_NUM_WORDS ||
		    first * 4U != MT6899_LVTS_CALIB_TOTAL_BYTES)
			return -EINVAL;
	}

	/*
	 * Binary pattern across the whole set is the same
	 * missing-data pattern as constant fill, one step
	 * removed: alternating two in-range values passes
	 * every per-cell check above (no multi-word cell is
	 * constant, nothing is a sentinel), yet 29 words /
	 * 9 cells of calibration carrying at most two
	 * distinct values is a test pattern from an
	 * unprogrammed or read-failed efuse, not data.
	 * Reject it whatever the two values are; no
	 * coefficient or threshold value is invented here.
	 */
	{
		unsigned int distinct_words = 0;
		unsigned int j;

		for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++) {
			bool seen = false;

			for (j = 0; j < i; j++) {
				if (words[j] == words[i]) {
					seen = true;
					break;
				}
			}
			if (!seen)
				distinct_words++;
		}
		if (distinct_words <= 2U)
			return -ENODATA;
	}

	/*
	 * Unicidade entre celulas: a word duplicated in a
	 * different cell means two sensors/cells share one
	 * coefficient word -- copied or aliased efuse data.
	 * It passes per-cell presence (no cell is constant)
	 * and the binary pattern check (many distinct words
	 * remain) and can lie inside every proven range, so
	 * only this pairwise cross-cell comparison catches
	 * it.  Offsets are derived from the exact lengths,
	 * like everywhere else; a repeat inside one cell is
	 * not compared, on purpose (see header comment).
	 */
	{
		unsigned int a, b, first_a = 0;

		for (a = 0; a < MT6899_LVTS_CALIB_NUM_CELLS; a++) {
			unsigned int count_a =
				mt6899_lvts_calib_cell_lengths[a] / 4U;
			unsigned int first_b = first_a + count_a;

			for (b = a + 1U;
			     b < MT6899_LVTS_CALIB_NUM_CELLS; b++) {
				unsigned int count_b =
					mt6899_lvts_calib_cell_lengths[b] /
					4U;
				unsigned int x, y;

				for (x = 0; x < count_a; x++) {
					for (y = 0; y < count_b; y++) {
						if (words[first_a + x] ==
						    words[first_b + y])
							return -ENODATA;
					}
				}
				first_b += count_b;
			}
			first_a += count_a;
		}
	}

	if (!proof->ranges ||
	    proof->num_ranges != MT6899_LVTS_CALIB_NUM_WORDS)
		return -ENODATA;
	/*
	 * Range-table validity first, so a malformed table
	 * stays -EINVAL even when a word is also a sentinel:
	 * inverted, degenerate (min == max restates the word
	 * instead of bounding it) and sentinel-inclusive
	 * ranges all prove nothing.
	 */
	for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++) {
		if (proof->ranges[i].min >= proof->ranges[i].max)
			return -EINVAL;
		if (proof->ranges[i].min == 0U ||
		    proof->ranges[i].max == 0xffffffffU)
			return -EINVAL;
	}
	for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++) {
		/*
		 * A single sentinel word is missing/saturated
		 * data (-ENODATA), not a coefficient that
		 * merely falls outside its range, even when
		 * its cell stays live via its other words.
		 */
		if (words[i] == 0U || words[i] == 0xffffffffU)
			return -ENODATA;
		if (words[i] < proof->ranges[i].min ||
		    words[i] > proof->ranges[i].max)
			return -ERANGE;
	}
	return 0;
}

/*
 * Enable gate: propagates a proof failure, otherwise still
 * -ENODEV.  There is deliberately no success return.
 */
static inline int
mt6899_lvts_calib_enable_gate(
		const mt6899_lvts_calib_u32 *lengths,
		const mt6899_lvts_calib_u32 *words,
		const struct mt6899_lvts_calib_proof *proof)
{
	int ret = mt6899_lvts_calib_validate_proof(lengths, words,
						   proof);

	if (ret)
		return ret;
	return -ENODEV;
}

/*
 * Coefficient extraction: never yields a value.  On proof
 * failure the error propagates; on structural proof it is
 * still -ENODEV because the field layout and conversion
 * are unproven.  *out is left untouched in every case, so
 * a caller can never consume a default or partial value.
 */
static inline int
mt6899_lvts_calib_coefficient(
		const mt6899_lvts_calib_u32 *lengths,
		const mt6899_lvts_calib_u32 *words,
		const struct mt6899_lvts_calib_proof *proof,
		unsigned int index, mt6899_lvts_calib_u32 *out)
{
	int ret;

	if (!out || index >= MT6899_LVTS_CALIB_NUM_WORDS)
		return -EINVAL;
	ret = mt6899_lvts_calib_validate_proof(lengths, words,
					       proof);
	if (ret)
		return ret;
	return -ENODEV;
}

/*
 * Per-cell coefficient extraction gate: the flat index gate
 * above cannot tell which cell a word belongs to, so a
 * caller walking cells could silently read the first word
 * of the next cell as this cell's coefficient (the same
 * aliasing the channel gate rejects for sensors).  Here
 * cell must be 0..8 and word_in_cell must lie strictly
 * inside that cell's exact length: word_in_cell equal to
 * the cell's word count is the next cell's first word and
 * is -EINVAL, never wrapped, clamped or aliased.  The flat
 * index is derived by accumulating the exact lengths (no
 * offset table to drift), then the flat gate decides:
 * proof failure propagates, structural proof is still
 * -ENODEV, and *out is left untouched in every case.
 */
static inline int
mt6899_lvts_calib_cell_coefficient(
		const mt6899_lvts_calib_u32 *lengths,
		const mt6899_lvts_calib_u32 *words,
		const struct mt6899_lvts_calib_proof *proof,
		unsigned int cell, unsigned int word_in_cell,
		mt6899_lvts_calib_u32 *out)
{
	unsigned int first = 0;
	unsigned int i;
	int ret;

	if (!out || cell >= MT6899_LVTS_CALIB_NUM_CELLS)
		return -EINVAL;
	if (word_in_cell >=
	    mt6899_lvts_calib_cell_lengths[cell] / 4U)
		return -EINVAL;
	for (i = 0; i < cell; i++)
		first += mt6899_lvts_calib_cell_lengths[i] / 4U;
	ret = mt6899_lvts_calib_coefficient(lengths, words, proof,
					    first + word_in_cell, out);
	return ret;
}

#endif /* MT6899_LVTS_CALIB_H */
