# Lane 39 LVTS: objeto + host test de bancada. HW=0,
# NAO-FLASHABLE, sem acesso a hardware/eFuse/cooling.
# Build autorizado: local build machine, -j12, nice -n 10, flock.
CC ?= cc
CFLAGS ?= -O2 -Wall -Wextra -Werror -std=c11

all: lvts39_calib_shape.o host_test_lvts39

lvts39_calib_shape.o: lvts39_calib_shape.c lvts39_calib_shape.h
	$(CC) $(CFLAGS) -c $< -o $@

host_test_lvts39: host_test_lvts39.c lvts39_calib_shape.h
	$(CC) $(CFLAGS) $< -o $@

check: host_test_lvts39
	./host_test_lvts39

clean:
	rm -f lvts39_calib_shape.o host_test_lvts39

.PHONY: all check clean
