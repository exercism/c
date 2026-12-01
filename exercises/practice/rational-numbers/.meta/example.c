#include "rational_numbers.h"
#include <stdlib.h>
#include <math.h>

/*
 * Computes the root_degree-th root of a non-negative radicand.
 * exp_real() normalizes the exponent with reduce(r), guaranteeing the invariant
 * root_degree > 0 (so 1.0 / root_degree cannot divide by zero), and derives
 * radicand from a uint16_t base so radicand >= 0.
 */
static float nth_root(float radicand, int16_t root_degree)
{
   double reciprocal_degree = 1.0 / root_degree;
   return pow(radicand, reciprocal_degree);
}

static int16_t greatest_common_divisor(int n, int m)
{
   int16_t remainder;
   while (n != 0) {
      remainder = m % n;
      m = n;
      n = remainder;
   }
   return m;
}

rational_t reduce(rational_t r)
{
   if (r.numerator == 0)   // shortcut rational of 0
      return (rational_t){ 0, 1 };

   int16_t n = greatest_common_divisor(r.numerator, r.denominator);
   int16_t numerator = r.numerator / n;
   int16_t denominator = r.denominator / n;

   if (denominator < 0) {   // reduce sign
      denominator = -denominator;
      numerator = -numerator;
   }

   return (rational_t){ numerator, denominator };
}

rational_t add(rational_t r1, rational_t r2)
{
   // r1 + r2 = a1/b1 + a2/b2 = (a1 * b2 + a2 * b1) / (b1 * b2)
   int16_t numerator =
       r1.numerator * r2.denominator + r2.numerator * r1.denominator;
   int16_t denominator = 1;
   if (numerator != 0)
      denominator = r1.denominator * r2.denominator;
   return reduce((rational_t){ numerator, denominator });
}

rational_t subtract(rational_t r1, rational_t r2)
{
   // r1 - r2 = a1/b1 - a2/b2 = (a1 * b2 - a2 * b1) / (b1 * b2)
   int16_t numerator =
       r1.numerator * r2.denominator - r2.numerator * r1.denominator;
   int16_t denominator = 1;
   if (numerator != 0)
      denominator = r1.denominator * r2.denominator;
   return reduce((rational_t){ numerator, denominator });
}

rational_t multiply(rational_t r1, rational_t r2)
{
   // r1 * r2 = (a1 * a2) / (b1 * b2)
   int16_t numerator = r1.numerator * r2.numerator;
   int16_t denominator = r1.denominator * r2.denominator;
   return reduce((rational_t){ numerator, denominator });
}

rational_t divide(rational_t r1, rational_t r2)
{
   // r1 / r2 = (a1 * b2) / (a2 * b1)
   int16_t numerator = r1.numerator * r2.denominator;
   int16_t denominator = r2.numerator * r1.denominator;
   if (denominator < 0) {   // reduce sign
      denominator = -denominator;
      numerator = -numerator;
   }
   return reduce((rational_t){ numerator, denominator });
}

rational_t absolute(rational_t r)
{
   // |a/b| = |a|/|b|
   int16_t numerator = abs(r.numerator);
   int16_t denominator = abs(r.denominator);
   return reduce((rational_t){ numerator, denominator });
}

rational_t exp_rational(rational_t r, int16_t n)
{
   if (n == 0)   // shortcut power of 0
      return (rational_t){ 1, 1 };
   if (r.numerator == 0)   // shortcut rational of 0
      return (rational_t){ 0, 1 };

   int16_t numerator;
   int16_t denominator;
   int16_t m = abs(n);

   if (n < 0) {
      // r^n = (b^|n|)/(a^|n|)
      numerator = pow(r.denominator, m);
      denominator = pow(r.numerator, m);
   } else {
      // r^n = (a^|n|)/(b^|n|)
      numerator = pow(r.numerator, m);
      denominator = pow(r.denominator, m);
   }
   return reduce((rational_t){ numerator, denominator });
}

float exp_real(uint16_t n, rational_t r)
{
   if (r.numerator == 0)   // shortcut power of 0
      return 1.0f;

   r = reduce(r);

   // x^(a/b) = root(x^a, b), where root(p, q) is the qth root of p
   float p = pow(n, r.numerator);
   return nth_root(p, r.denominator);
}
