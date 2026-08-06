#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "seals.h"          /* generated: SEAL_0..SEAL_3 */

#define PREFIX "HIBCHB26{"
#define BODY_LEN 16

static long broken_seal(const char *in)
{
    size_t plen = sizeof(PREFIX) - 1;
    size_t n = strlen(in);

    if (n != plen + BODY_LEN + 1)            return -1;
    if ((long)memcmp(in, PREFIX, plen))      return -1;
    if ((long)memcmp(in + n - 1, "}", 1))    return -1;

    uint32_t c0, c1, c2, c3;
    memcpy(&c0, in + plen +  0, 4);
    memcpy(&c1, in + plen +  4, 4);
    memcpy(&c2, in + plen +  8, 4);
    memcpy(&c3, in + plen + 12, 4);

    if (c0 != SEAL_0) return 1;
    if (c1 != SEAL_1) return 2;
    if (c2 != SEAL_2) return 3;
    if (c3 != SEAL_3) return 4;
    return 0;
}

int main(int argc, char **argv)
{
    char buf[64];

    if (argc > 1) {
        strncpy(buf, argv[1], sizeof(buf) - 1);
        buf[sizeof(buf) - 1] = '\0';
    } else {
        fputs("weave the seal> ", stdout);
        fflush(stdout);
        if (!fgets(buf, sizeof(buf), stdin)) return 1;
        buf[strcspn(buf, "\r\n")] = '\0';
    }

    long r = broken_seal(buf);
    if (r < 0) { puts("that is not a hand seal."); return 1; }
    if (r > 0) { printf("hand seal %ld/4 is malformed.\n", r); return 1; }
    puts("jutsu complete. believe it.");
    return 0;
}
