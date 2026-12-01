#include "grains.h"

#define NUMBER_OF_SQUARES (64)

/*
 * Fixed-domain O(1) time, O(1) space: validates 1 <= index <= NUMBER_OF_SQUARES
 * (uint8_t prevents signed negative wrap-around bypass; (uint8_t)-1 == 255 > 64)
 * and computes 2^(index - 1) in one 64-bit shift without loops or allocations.
 */
uint64_t square(uint8_t index)
{
   if ((!index) || (index > NUMBER_OF_SQUARES)) {
      return 0;
   }

   return (uint64_t)1 << (index - 1);
}

/*
 * Fixed-bound O(1) time (64 iterations of square()), O(1) space: chessboard
 * size is fixed at NUMBER_OF_SQUARES (64), summing 2^0..2^63 into uint64_t
 * (2^64 - 1 = UINT64_MAX, fitting without overflow).
 */
uint64_t total(void)
{
   uint64_t result = 0;

   for (uint8_t i = 1; i <= NUMBER_OF_SQUARES; i++) {
      result += square(i);
   }

   return result;
}
