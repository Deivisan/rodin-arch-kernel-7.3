/* SPDX-License-Identifier: GPL-2.0 */
/* Compile-only stub: ops type only. Deliberately NO declaration of
 * suspend_set_ops(): referencing it must fail compilation here. */
#ifndef _STUB_LINUX_SUSPEND_H
#define _STUB_LINUX_SUSPEND_H
typedef int suspend_state_t;
struct platform_suspend_ops {
	int (*valid)(suspend_state_t state);
	int (*begin)(suspend_state_t state);
	int (*prepare)(void);
	int (*enter)(suspend_state_t state);
	/* No wake/finish/end/recover fields: resume callbacks must
	 * not compile here until a measured resume path exists. */
};
#endif
