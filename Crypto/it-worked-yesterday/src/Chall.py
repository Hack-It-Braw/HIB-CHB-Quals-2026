#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import math
import os
import socketserver

from Crypto.Util.number import getPrime, getRandomRange

FLAG = (os.environ.get("GZCTF_FLAG") or os.environ.get("FLAG") or "HIBCHB26{c4l3nd4r_s41d_n0_th3_t04st3r_s41d_y35_l0c4l}").encode()
P_BITS = int(os.environ.get("P_BITS", "113"))
ORDER = int(os.environ.get("ORDER", "4"))
DROP = int(os.environ.get("DROP", "8"))
SAMPLES = int(os.environ.get("SAMPLES", "18"))
PORT = int(os.environ.get("CTF_PORT") or os.environ.get("PORT", "31340"))


def determinant(matrix: list[list[int]]) -> int:
    work = [row[:] for row in matrix]
    n = len(work)
    sign, previous = 1, 1
    for col in range(n - 1):
        pivot_row = next((r for r in range(col, n) if work[r][col]), None)
        if pivot_row is None:
            return 0
        if pivot_row != col:
            work[col], work[pivot_row] = work[pivot_row], work[col]
            sign *= -1
        pivot = work[col][col]
        for row in range(col + 1, n):
            for j in range(col + 1, n):
                work[row][j] = (work[row][j] * pivot - work[row][col] * work[col][j]) // previous
            work[row][col] = 0
        previous = pivot
    return sign * work[-1][-1]


def shared_hankel_divisor(values: list[int], order: int) -> int:
    common = 0
    for offset in range(len(values) - 2 * order):
        hankel = [[values[offset + i + j] for j in range(order + 1)] for i in range(order + 1)]
        common = math.gcd(common, abs(determinant(hankel)))
    return common


def stream_xor(msg: bytes, modulus: int, seed: list[int]) -> bytes:
    width = (modulus.bit_length() + 7) // 8
    material = modulus.to_bytes(width, "big")
    material += b"|".join(value.to_bytes(width, "big") for value in seed)
    stream = hashlib.shake_256(b"braided-clock-v4|" + material).digest(len(msg))
    return bytes(a ^ b for a, b in zip(msg, stream))


def make_instance() -> dict:
    while True:
        modulus = getPrime(P_BITS)
        coefficients = [getRandomRange(1, modulus) for _ in range(ORDER)]
        sequence = [getRandomRange(0, modulus) for _ in range(ORDER)]
        while len(sequence) < DROP + SAMPLES:
            sequence.append(sum(a * b for a, b in zip(coefficients, sequence[-ORDER:])) % modulus)
        states = sequence[DROP:DROP + SAMPLES]

        coefficient_matrix = [states[i:i + ORDER] for i in range(ORDER)]
        if determinant(coefficient_matrix) % modulus == 0:
            continue
        if shared_hankel_divisor(states, ORDER) != modulus:
            continue
        seed = sequence[:ORDER]
        break

    return {
        "order": ORDER,
        "drop": DROP,
        "modulus_bits": P_BITS,
        "states": states,
        "ciphertext_hex": stream_xor(FLAG, modulus, seed).hex(),
    }


class Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        self.wfile.write(json.dumps(make_instance(), indent=2).encode() + b"\n")
        self.wfile.flush()


if __name__ == "__main__":
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("0.0.0.0", PORT), Handler) as server:
        server.serve_forever()
