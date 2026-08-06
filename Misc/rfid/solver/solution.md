# Author Solution: RFID

## Intended path

The player receives only a noisy demodulated-envelope ADC dump. The intended
steps are:

1. Load `rfid_trace_i16le.bin` as signed 16-bit little-endian samples.
2. Detrend the slow baseline drift.
3. Estimate or brute-force the bit period. The intended bit period is `128` samples.
4. Manchester-decode by comparing the average amplitude in the first and second
   half of each candidate bit period.
5. Try both Manchester polarities and every possible bit phase.
6. Search the decoded stream for EM4100-style 64-bit frames:
   - 9 header bits set to `1`
   - 10 rows of `4 data bits + 1 even row parity bit`
   - 4 even column parity bits
   - 1 stop bit set to `0`
7. Extract each 5-byte frame payload.
8. Interpret byte 0 as the chunk index and bytes 1–4 as flag bytes.
9. Sort chunks by index and concatenate bytes. Strip null padding.

## Embedded flag

```text
HIBCHB26{C0ngr4ts_Y0U_M4n4g3d_to_Rec0v3r_d4_k3y_D15EA5ED26}
```

## Chunk table

| Index | Payload bytes | ASCII |
|---:|---|---|
| 0 | `0048494243` | `HIBC` |
| 1 | `0148423236` | `HB26` |
| 2 | `027B43306E` | `{C0n` |
| 3 | `0367723474` | `gr4t` |
| 4 | `04735F5930` | `s_Y0` |
| 5 | `05555F4D34` | `U_M4` |
| 6 | `066E346733` | `n4g3` |
| 7 | `07645F746F` | `d_to` |
| 8 | `085F526563` | `_Rec` |
| 9 | `0930763372` | `0v3r` |
| 10 | `0A5F64345F` | `_d4_` |
| 11 | `0B6B33795F` | `k3y_` |
| 12 | `0C44313545` | `D15E` |
| 13 | `0D41354544` | `A5ED` |
| 14 | `0E32367D00` | `26}\\x00` |
