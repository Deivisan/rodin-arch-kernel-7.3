/* SPDX-License-Identifier: GPL-2.0 */
/* Compile-only stub: of_device_id shape + read-only DT-shape
 * inspection decls (lane1-2143). No DT parsing, no actuation:
 * the four of_* readers are extern so they show up in the .o
 * symbol audit, where the checker allowlists exactly them. */
#ifndef _STUB_LINUX_OF_H
#define _STUB_LINUX_OF_H
struct device_node;
struct of_device_id { const char *compatible; const void *data; };
int of_property_read_string(const struct device_node *np,
			    const char *propname, const char **out_string);
int of_property_count_strings(const struct device_node *np,
			      const char *propname);
int of_get_child_count(const struct device_node *np);
int of_property_present(const struct device_node *np,
			const char *propname);
#endif
