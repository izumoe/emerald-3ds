/* Millisecond clock shim for the Mbed TLS platform abstraction.
 * This source belongs to the Emerald port; upstream library files are intact.
 */
#ifndef __3DS__
#define _POSIX_C_SOURCE 200809L
#endif
#include "mbedtls/platform_time.h"
#ifdef __3DS__
#include <3ds.h>
#else
#include <time.h>
#endif

mbedtls_ms_time_t mbedtls_ms_time(void)
{
#ifdef __3DS__
    return (mbedtls_ms_time_t) (svcGetSystemTick() / CPU_TICKS_PER_MSEC);
#else
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0)
        return (mbedtls_ms_time_t) time(NULL) * 1000;
    return (mbedtls_ms_time_t) now.tv_sec * 1000 + now.tv_nsec / 1000000;
#endif
}
