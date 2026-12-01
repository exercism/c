# Grains – Complexity & Fixed-Domain Cost Analysis

## Exercise

`exercises/practice/grains`

## Supported Input Domain

The exercise models a fixed 64-square chessboard (`NUMBER_OF_SQUARES = 64` in `exercises/practice/grains/.meta/example.c`):
- `square(uint8_t index)`:
  - Valid domain: `1 <= index <= 64` (1-indexed square number; e.g. `1`, `32`, `64`).
  - Invalid inputs: `index == 0`, `index > 64` (e.g. `65`), or signed negative literals like `-1` converted to `uint8_t` (`255 > 64`), all returning `0`.
- `total(void)`: takes no input (`void`) and sums squares `1..64` (`2^64 - 1 = 18446744073709551615`).

Because `uint64_t` holds 64 bits and the board size is fixed at 64, the exercise domain is **fixed-size** rather than variable-`N`.

## Branch & Operation Table (Algorithm Work Only)

| Call / Input | Domain Role | Guard Checks | Loop Iterations | Bit-Shifts / Additions | Time & Space |
|---|---|---|---|---|---|
| `square(0)` | Invalid (`0`) | `1` (`!index` true) | `0` | `0` shifts, `0` adds | `O(1)` time, `O(1)` space |
| `square(65)` / `square((uint8_t)-1)` | Invalid (`> 64`) | `2` (`!index` false, `index > 64` true) | `0` | `0` shifts, `0` adds | `O(1)` time, `O(1)` space |
| `square(1)` | Valid min (`1`) | `2` (both false) | `0` | `1` subtraction, `1` `uint64_t` shift | `O(1)` time, `O(1)` space |
| `square(32)` | Valid mid (`32`) | `2` (both false) | `0` | `1` subtraction, `1` `uint64_t` shift | `O(1)` time, `O(1)` space |
| `square(64)` | Valid max (`64`) | `2` (both false) | `0` | `1` subtraction, `1` `uint64_t` shift | `O(1)` time, `O(1)` space |
| `total()` | Fixed 64-square sum | `64 * 2` inside `square(i)` + `65` loop checks | `64` (`i = 1..64`) | `64` subtractions, `64` shifts, `64` additions | Fixed-bound `O(1)` time, `O(1)` space |

## Measured Timings vs Compilation & Process Overhead

`work/R48-T035/check.py` asserts specification correctness (`<assert.h>` on `0`, `(uint8_t)-1`, `65`, `1`, `32`, `64`, and `total()`, plus all 11 Unity tests) before taking 5 in-process `clock_gettime(CLOCK_MONOTONIC, ...)` repetitions per input (writing the return value to a `volatile uint64_t` sink):

- **Compilation (`cc -std=c99 -O2`)**: `85.54–139.37 ms` (one-time build cost, excluded from algorithm timing)
- **No-op process startup median (5 reps)**: `2.67–4.91 ms` (OS process spawn cost, excluded from algorithm timing)
- **In-process algorithm medians (5 reps each)**:
  - `square(1)`: `0 ns` median (`[1000, 0, 0, 0, 0]` / `[3000, 0, 0, 0, 0]` ns)
  - `square(32)`: `0 ns` median (`[0, 0, 0, 0, 0]` / `[0, 0, 0, 1000, 0]` ns)
  - `square(64)`: `0 ns` median (`[0, 0, 0, 0, 0]` ns)
  - `total()`: `0 ns` median (`[0, 0, 0, 0, 0]` ns)

## Limit of the Conclusion

- **Fixed-size bound**: `NUMBER_OF_SQUARES` is fixed at `64` (matching the 64-bit width of `uint64_t`), so scaling beyond 64 squares is outside the specification and unsupported by `uint64_t`.
- **Timer resolution**: On macOS, `CLOCK_MONOTONIC` ticks at `1000 ns` (1 microsecond) granularity. Single-call `O(1)` and constant-bound 64-step operations complete below timer tick resolution, confirming that algorithm work is negligible relative to process startup (`~2.7–4.9 ms`) and compilation (`~86–139 ms`), without claiming an unmeasured speedup.

## Automated Validation

```bash
python3 work/R48-T035/check.py
```

Evidence is recorded under `work/R48-T035/`:
- `work/R48-T035/checker-results.txt`
- `work/R48-T035/test-inputs.txt`
- `work/R48-T035/tool-versions.txt`
