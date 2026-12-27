/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Host stub of <linux/errno.h>.  Never used by a kernel build.
 * Values are the asm-generic kernel ones; they are defined here
 * instead of including <errno.h> because glibc's bits/errno.h
 * itself includes <linux/errno.h>, which would resolve back to
 * this stub and leave every macro undefined.
 */
#ifndef __STUB_LINUX_ERRNO_H
#define __STUB_LINUX_ERRNO_H

#ifndef EIO
#define EIO		5
#endif
#ifndef EACCES
#define EACCES		13
#endif
#ifndef EINVAL
#define EINVAL		22
#endif
#ifndef ENODATA
#define ENODATA		61
#endif
#ifndef ETIMEDOUT
#define ETIMEDOUT	110
#endif

#endif
