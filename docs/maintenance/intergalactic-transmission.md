# Intergalactic Transmission – Mutation-Driven Regression Maintenance

## Exercise

`exercises/practice/intergalactic-transmission`

## Deliberate Mutant of `transmit_sequence`

In a temporary copy of `exercises/practice/intergalactic-transmission/.meta/example.c`, a single-line mutation was introduced in `transmit_sequence` during the trailing-bits flush (`if (bit_count > 0)`):

- **Original (`.meta/example.c:35`)**:
  ```c
  cur <<= 7 - bit_count;
  ```
- **Mutant**:
  ```c
  cur <<= 0;
  ```

This mutant preserves the loop over full 7-bit groups and the `parity & 1` calculation, but omits the `7 - bit_count` left-shift that zero-pads the remaining `bit_count < 7` payload bits into the upper positions (`7..8-bit_count`) before placing the parity bit in bit `0`.

## Rejecting Test Case & Smallest Input

- **Canonical suite coverage**: All 26 canonical cases (11 `transmit_sequence` + 15 `decode_message`, 0 excluded) pass against the unmodified `.meta/example.c`.
- **Why earlier 1-byte tests pass on the mutant**:
  - `f99d4046-b429-4582-9324-f0bcac7ab51c` (`test_transmit_sequence_empty_message`, `[]`): `bit_count == 0`, flush branch skipped.
  - `ee27ea2d-8999-4f23-9275-8f6879545f86` (`test_transmit_sequence_0x00_is_transmitted_as_0x0000`, `{ 0x00 }`): remaining bit is `0` (`cur == 0`), so `0 << 6 == 0`.
  - `97f27f98-8020-402d-be85-f21ba54a6df0` (`test_transmit_sequence_0x02_is_transmitted_as_0x0300`, `{ 0x02 }`): 8th bit is `0`, so `cur == 0`.
  - `24712fb9-0336-4e2f-835e-d2350f29c420` (`test_transmit_sequence_0x06_is_transmitted_as_0x0600`, `{ 0x06 }`): 8th bit is `0`, so `cur == 0`.
- **Smallest rejecting existing test case**:
  - **UUID**: `7630b5a9-dba1-4178-b2a0-4a376f7414e0`
  - **Test function**: `test_transmit_sequence_0x05_is_transmitted_as_0x0581`
  - **Input**: `{ 0x05 }` (1 byte, minimum non-empty message length in C)
  - **Expected**: `{ 0x05, 0x81 }` (`byte[1] == 0x81` / `129`)
  - **Mutant actual**: `{ 0x05, 0x03 }` (`byte[1] == 0x03` / `3`) — Unity fails the `TEST_ASSERT_EQUAL_UINT8_ARRAY` assertion at byte index 1.
- **Smallest numeric 1-byte input allowed by the specification**:
  - **Input**: `{ 0x01 }`
  - **Original expected**: `{ 0x00, 0x81 }`
  - **Mutant actual**: `{ 0x00, 0x03 }`

## Automated Check & Evidence

Run the scratch validation (both original reference and mutant) without modifying working-tree exercise source files:

```bash
python3 work/R48-T033/check.py
```

Evidence is saved under `work/R48-T033/`:
- `work/R48-T033/checker-results.txt`
- `work/R48-T033/test-inputs.txt`
- `work/R48-T033/tool-versions.txt`
