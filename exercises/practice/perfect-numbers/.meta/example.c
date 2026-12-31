#include "perfect_numbers.h"

static long long aliquot_sum(int n)
{
   if (n == 1) {
      return 0;
   }
   long long result = 1;
   long long i;
   for (i = 2; i * i < n; ++i) {
      if ((n % i) == 0) {
         result += i + (n / i);
      }
   }
   return result + (i * i == n ? i : 0);
}

kind classify_number(int n)
{
   kind class = ERROR;
   if (n > 0) {
      long long sum = aliquot_sum(n);
      if (sum > n) {
         class = ABUNDANT_NUMBER;
      } else if (sum < n) {
         class = DEFICIENT_NUMBER;
      } else {
         class = PERFECT_NUMBER;
      }
   }
   return class;
}
