#pragma once
#include <stdbool.h>
#include <stddef.h>
struct device_node { int dummy; };
struct device { struct device_node *of_node; };
struct of_device_id { const char *compatible; const void *data; };
static inline bool of_property_present(const struct device_node *np,
				       const char *name)
{ (void)np; (void)name; return false; }
static inline const void *of_device_get_match_data(
	const struct device *dev)
{ (void)dev; return NULL; }
static inline int of_property_count_strings(
		const struct device_node *np, const char *name)
{ (void)np; (void)name; return -22; }
static inline int of_property_read_string_index(
		const struct device_node *np, const char *name,
		int index, const char **out)
{ (void)np; (void)name; (void)index; (void)out; return -22; }
