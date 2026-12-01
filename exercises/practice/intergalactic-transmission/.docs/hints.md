# Hints

## Padding the final partial 7-bit chunk

Each transmitted byte holds **7 payload bits** in bit positions `7..1` (MSB-first) and **1 even-parity bit** in bit `0` (the rightmost bit).

When the message bit length (`8 * message_length`) is not divisible by 7, the final transmission starts with `k` remaining data bits (`1 <= k < 7`). Those `k` bits must be placed in the **most significant** `k` positions of the byte (`7` down to `8 - k`), with `7 - k` zero bits filling the remaining payload positions before placing the parity bit in bit `0`.

### Diagnostic check

Inputs whose trailing `k` bits are all `0` (such as `{ 0x00 }`, `{ 0x02 }`, or `{ 0x06 }`) still produce `0x00` for the final byte even if you forget the `7 - k` zero-padding shift.

Test with a 1-byte input whose final bit is `1`, such as `{ 0x01 }`:
- Binary: `0000000` (first 7 bits, even parity `0` -> `0x00`), followed by trailing bit `1`
- With `7 - 1 = 6` trailing zero-padding bits before parity: `1` -> `1000000_` -> `10000001` (`0x81`), giving `{ 0x00, 0x81 }`
- Without shifting the remaining bit into the high payload position: `00000011` (`0x03`), giving the wrong output `{ 0x00, 0x03 }`
