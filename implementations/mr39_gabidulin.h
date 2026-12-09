#ifndef MR39_GABIDULIN_H
#define MR39_GABIDULIN_H

#include <stdint.h>

enum { MR_LENGTH = 39, MR_DIMENSION = 7, MR_RADIUS = 16 };
typedef uint64_t mr_field;

mr_field mr_evaluate(const mr_field coefficients[MR_DIMENSION], mr_field x);
int mr_decode(const mr_field received[MR_LENGTH], mr_field message[MR_DIMENSION]);

#endif
