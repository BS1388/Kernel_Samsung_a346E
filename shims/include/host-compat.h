/* Host build compatibility shim for the SM-A346E kernel build.
 *
 * Kernel 6.6's tools/include/linux/types.h and include/uapi/linux/types.h do
 * not define __u128 or __s128, but the distro kernel headers in /usr/include
 * use them in asm/ptrace.h and asm/sigcontext.h.  When the 6.6 tools headers
 * come first in the include path, host programs that also include the distro
 * headers fail with "unknown type name '__u128'".  Needed by host programs
 * whose include path mixes the 6.6 tools headers with <asm/ptrace.h> or
 * <asm/sigcontext.h> from the distro headers.
 *
 * The header is force-included (-include) for host programs only.  It
 * declares the two types the way upstream linux/types.h declares them, so a
 * later redeclaration from the distro headers is an identical typedef.
 */
#ifndef __A346E_HOST_COMPAT_H
#define __A346E_HOST_COMPAT_H

#if defined(__SIZEOF_INT128__) && !defined(__ASSEMBLY__)
#ifndef __A346E_U128_DECLARED
#define __A346E_U128_DECLARED
typedef __signed__ __int128 __s128 __attribute__((aligned(16)));
typedef unsigned __int128 __u128 __attribute__((aligned(16)));
#endif
#endif

#endif /* __A346E_HOST_COMPAT_H */
