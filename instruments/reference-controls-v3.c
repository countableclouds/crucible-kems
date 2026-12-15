/* Fixed-work scheduling controls, not cryptographic resource measurements.
 * Keep operation counts fixed across sessions. Do not normalize KEM timings
 * with these numbers or call monotonic nanoseconds "CPU cycles".
 */
#define _POSIX_C_SOURCE 200809L
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static uint64_t clock_ns(clockid_t clock) {
    struct timespec t;
    if (clock_gettime(clock, &t) != 0) exit(2);
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}

static uint64_t mix(uint64_t x) {
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    return x * UINT64_C(2685821657736338717);
}

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    /* Keep the original 16 MiB workload as a separately named observation.
     * All four buffers receive exactly 2^27 word updates before the checksum.
     * Sizes are fixed by the public schedule, never selected by timing. */
    unsigned shift = 0;
    if (strcmp(argv[1], "memory-4mib") == 0) shift = 19;
    else if (strcmp(argv[1], "memory-8mib") == 0) shift = 20;
    else if (strcmp(argv[1], "memory-sweep") == 0) shift = 21;
    else if (strcmp(argv[1], "memory-64mib") == 0) shift = 23;
    int memory = shift != 0;
    int integer = strcmp(argv[1], "integer-mix") == 0;
    int self_test = strcmp(argv[1], "self-test") == 0;
    if (!memory && !integer && !self_test) return 2;
    const size_t words = memory ? ((size_t)1 << shift) : 0;
    const uint64_t iterations = self_test ? 1024 : (UINT64_C(1) << 25);
    const unsigned passes = memory ? 1u << (27 - shift) : 0;
    uint64_t *buffer = words ? malloc(words * sizeof(*buffer)) : NULL;
    if (words && !buffer) return 3;
    /* Allocate and touch all pages before the memory control's timed interval.
     * This boundary is specific to the control, not Crucible's KEM boundary. */
    for (size_t i = 0; i < words; ++i) buffer[i] = (uint64_t)i + 1;
    uint64_t x = UINT64_C(0x123456789abcdef);
    uint64_t start = clock_ns(CLOCK_MONOTONIC);
    uint64_t cpu_start = clock_ns(CLOCK_PROCESS_CPUTIME_ID);
    if (memory) {
        for (unsigned p = 0; p < passes; ++p)
            for (size_t i = 0; i < words; ++i)
                buffer[i] = mix(buffer[i] + p);
        for (size_t i = 0; i < words; ++i) x ^= buffer[i];
    } else {
        for (uint64_t i = 0; i < iterations; ++i) x = mix(x);
    }
    uint64_t cpu_elapsed = clock_ns(CLOCK_PROCESS_CPUTIME_ID) - cpu_start;
    uint64_t elapsed = clock_ns(CLOCK_MONOTONIC) - start;
    free(buffer);
    if (!elapsed || !cpu_elapsed) return 4;
    printf("{\"control\":\"%s\",\"elapsed_ns\":%" PRIu64
           ",\"process_cpu_ns\":%" PRIu64 ",\"checksum\":\"%016" PRIx64
           "\",\"iterations\":%" PRIu64 ",\"working_bytes\":%zu}\n",
           argv[1], elapsed, cpu_elapsed, x,
           memory ? (uint64_t)words * passes : iterations, words * sizeof(uint64_t));
    return 0;
}
