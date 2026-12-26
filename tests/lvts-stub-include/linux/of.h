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
