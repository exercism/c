#include <stdlib.h>
#include "test-framework/unity.h"
#include "diamond.h"

void setUp(void)
{
}

void tearDown(void)
{
}

static void test_degenerate_case_with_a_single_a_row(void)
{
   const char letter = 'A';
   const char *expected[] = {
      // clang-format off
      "A"
      // clang-format on
   };
   char **diamond = make_diamond(letter);
   TEST_ASSERT_EQUAL_STRING_ARRAY(expected, diamond, 1);
   free_diamond(diamond);
}

static void
test_degenerate_case_with_no_row_containing_3_distinct_groups_of_spaces(void)
{
   TEST_IGNORE();   // delete this line to run test
   const char letter = 'B';
   const char *expected[] = {
      // clang-format off
      " A ",
      "B B",
      " A "
      // clang-format on
   };
   char **diamond = make_diamond(letter);
   TEST_ASSERT_EQUAL_STRING_ARRAY(expected, diamond, 3);
   free_diamond(diamond);
}

static void test_smallest_non_degenerate_case_with_odd_diamond_side_length(void)
{
   TEST_IGNORE();
   const char letter = 'C';
   const char *expected[] = {
      // clang-format off
      "  A  ",
      " B B ",
      "C   C",
      " B B ",
      "  A  "
      // clang-format on
   };
   char **diamond = make_diamond(letter);
   TEST_ASSERT_EQUAL_STRING_ARRAY(expected, diamond, 5);
   free_diamond(diamond);
}

static void
test_smallest_non_degenerate_case_with_even_diamond_side_length(void)
{
   TEST_IGNORE();
   const char letter = 'D';
   const char *expected[] = {
      // clang-format off
      "   A   ",
      "  B B  ",
      " C   C ",
      "D     D",
      " C   C ",
      "  B B  ",
      "   A   "
      // clang-format on
   };
   char **diamond = make_diamond(letter);
   TEST_ASSERT_EQUAL_STRING_ARRAY(expected, diamond, 7);
   free_diamond(diamond);
}

static void test_largest_possible_diamond(void)
{
   TEST_IGNORE();
   const char letter = 'Z';
   const char *expected[] = {
      // clang-format off
      "                         A                         ",
      "                        B B                        ",
      "                       C   C                       ",
      "                      D     D                      ",
      "                     E       E                     ",
      "                    F         F                    ",
      "                   G           G                   ",
      "                  H             H                  ",
      "                 I               I                 ",
      "                J                 J                ",
      "               K                   K               ",
      "              L                     L              ",
      "             M                       M             ",
      "            N                         N            ",
      "           O                           O           ",
      "          P                             P          ",
      "         Q                               Q         ",
      "        R                                 R        ",
      "       S                                   S       ",
      "      T                                     T      ",
      "     U                                       U     ",
      "    V                                         V    ",
      "   W                                           W   ",
      "  X                                             X  ",
      " Y                                               Y ",
      "Z                                                 Z",
      " Y                                               Y ",
      "  X                                             X  ",
      "   W                                           W   ",
      "    V                                         V    ",
      "     U                                       U     ",
      "      T                                     T      ",
      "       S                                   S       ",
      "        R                                 R        ",
      "         Q                               Q         ",
      "          P                             P          ",
      "           O                           O           ",
      "            N                         N            ",
      "             M                       M             ",
      "              L                     L              ",
      "               K                   K               ",
      "                J                 J                ",
      "                 I               I                 ",
      "                  H             H                  ",
      "                   G           G                   ",
      "                    F         F                    ",
      "                     E       E                     ",
      "                      D     D                      ",
      "                       C   C                       ",
      "                        B B                        ",
      "                         A                         "
      // clang-format on
   };
   char **diamond = make_diamond(letter);
   TEST_ASSERT_EQUAL_STRING_ARRAY(expected, diamond, 51);
   free_diamond(diamond);
}

int main(void)
{
   UNITY_BEGIN();

   RUN_TEST(test_degenerate_case_with_a_single_a_row);
   RUN_TEST(
       test_degenerate_case_with_no_row_containing_3_distinct_groups_of_spaces);
   RUN_TEST(test_smallest_non_degenerate_case_with_odd_diamond_side_length);
   RUN_TEST(test_smallest_non_degenerate_case_with_even_diamond_side_length);
   RUN_TEST(test_largest_possible_diamond);

   return UNITY_END();
}
