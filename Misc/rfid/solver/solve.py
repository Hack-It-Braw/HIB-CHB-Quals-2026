#!/usr/bin/env python3

from pathlib import Path
from collections import Counter, defaultdict
import sys
import numpy as np

def detrend_signal(samples):
    x = samples.astype(np.float64)

    span = np.percentile(x, 95) - np.percentile(x, 5)
    if span == 0:
        raise ValueError("flat trace")

    x = (x - np.median(x)) / span

    # Remove slow drift while preserving Manchester transitions.
    win = 4096
    kernel = np.ones(win) / win
    baseline = np.convolve(x, kernel, mode="same")
    return x - baseline

def validate_em4100(frame):
    if len(frame) != 64:
        return None

    if frame[:9] != [1] * 9:
        return None

    if frame[-1] != 0:
        return None

    pos = 9
    rows = []
    nibbles = []

    for _ in range(10):
        row = frame[pos:pos + 5]
        pos += 5

        data = row[:4]
        row_parity = row[4]

        # Even parity across data bits plus parity bit.
        if (sum(data) + row_parity) % 2 != 0:
            return None

        rows.append(data)
        nibbles.append(data)

    col_parity = frame[pos:pos + 4]

    for col in range(4):
        if (sum(row[col] for row in rows) + col_parity[col]) % 2 != 0:
            return None

    hex_payload = "".join(f"{int(''.join(map(str, nibble)), 2):X}" for nibble in nibbles)
    return bytes.fromhex(hex_payload)

def recover_payloads(trace_path):
    raw = np.fromfile(trace_path, dtype="<i2")
    x = detrend_signal(raw)

    found = Counter()

    for bit_samples in range(100, 156):
        half = bit_samples // 2
        if half <= 0:
            continue

        cumsum = np.concatenate([[0.0], np.cumsum(x)])

        for offset in range(bit_samples):
            bit_count = (len(x) - offset - bit_samples) // bit_samples
            if bit_count < 64:
                continue

            starts = offset + np.arange(bit_count) * bit_samples
            first = (cumsum[starts + half] - cumsum[starts]) / half
            second = (cumsum[starts + bit_samples] - cumsum[starts + half]) / (bit_samples - half)

            for polarity in (0, 1):
                if polarity == 0:
                    decoded = (second > first).astype(np.uint8).tolist()
                else:
                    decoded = (second < first).astype(np.uint8).tolist()

                for i in range(0, len(decoded) - 63):
                    payload = validate_em4100(decoded[i:i + 64])
                    if payload is not None:
                        found[payload] += 1

    return found

def assemble_flag(payload_counts):
    chunks = defaultdict(Counter)

    for payload, count in payload_counts.items():
        if len(payload) != 5:
            continue

        idx = payload[0]
        data = payload[1:]

        # Keep sane chunk indices and printable-ish payloads.
        if idx > 64:
            continue

        if all((b == 0 or 32 <= b <= 126) for b in data):
            chunks[idx][data] += count

    ordered = []
    for idx in sorted(chunks):
        data, count = chunks[idx].most_common(1)[0]
        ordered.append(data)

    recovered = b"".join(ordered).rstrip(b"\x00")

    # Trim to flag boundaries if extra decoys survive.
    start = recovered.find(b"HIBCHB26{")
    end = recovered.find(b"}", start)
    if start != -1 and end != -1:
        return recovered[start:end + 1].decode("ascii")

    return recovered.decode("ascii", errors="replace")

def main():
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} rfid_trace_i16le.bin")
        raise SystemExit(1)

    payload_counts = recover_payloads(Path(sys.argv[1]))

    if not payload_counts:
        print("No valid RFID payloads found.")
        raise SystemExit(2)

    print("Top recovered payloads:")
    for payload, count in payload_counts.most_common(30):
        printable = "".join(chr(b) if 32 <= b <= 126 else "." for b in payload)
        print(f"  {payload.hex().upper()}  count={count:<4}  ascii={printable}")

    print()
    flag = assemble_flag(payload_counts)
    print(f"Recovered flag: {flag}")

if __name__ == "__main__":
    main()
