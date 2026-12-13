/* Positive vectors only. The caller encodes messages independently. */
#include "mr39_gabidulin.h"
#include <inttypes.h>
#include <stdio.h>

int main(void) {
    unsigned cases;
    if (scanf("%u", &cases) != 1) return 1;
    for (unsigned row = 0; row < cases; ++row) {
        mr_field received[MR_LENGTH], expected[MR_DIMENSION], decoded[MR_DIMENSION];
        for (int j=0; j<MR_DIMENSION; ++j)
            if (scanf("%" SCNu64, &expected[j]) != 1) return 2;
        for (int j=0; j<MR_LENGTH; ++j)
            if (scanf("%" SCNu64, &received[j]) != 1) return 3;
        if (!mr_decode(received, decoded)) {
            fprintf(stderr, "decoder declined vector %u\n", row);
            return 4;
        }
        for (int j=0; j<MR_DIMENSION; ++j) {
            if (decoded[j] != expected[j]) {
                fprintf(stderr, "coefficient %d differs in vector %u\n", j, row);
                return 5;
            }
        }
    }
    return 0;
}
