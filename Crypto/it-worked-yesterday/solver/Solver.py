#!/usr/bin/env python3
from __future__ import annotations

import json
import math
import socket
import sys
from pathlib import Path

SOLVER_DIR = Path(__file__).resolve().parent
for candidate in (
    SOLVER_DIR,
    SOLVER_DIR.parent / "src",
    SOLVER_DIR.parent / "author",
    SOLVER_DIR.parent / "chall",
):
    if (candidate / "Chall.py").exists():
        sys.path.insert(0, str(candidate))
        break

from Chall import determinant, stream_xor


def load_instance() -> dict:
    if len(sys.argv) == 3:
        with socket.create_connection((sys.argv[1], int(sys.argv[2])), timeout=30) as sock:
            chunks = []
            while chunk := sock.recv(65536):
                chunks.append(chunk)
        return json.loads(b"".join(chunks))
    if len(sys.argv) == 2:
        return json.loads(Path(sys.argv[1]).read_text())
    raise SystemExit("usage: python3 Solver.py HOST PORT | instance.json")


def solve_square_mod(matrix: list[list[int]], target: list[int], modulus: int) -> list[int]:
    n = len(matrix)
    work = [[value % modulus for value in row] + [target[i] % modulus] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = next(r for r in range(col, n) if work[r][col])
        work[col], work[pivot] = work[pivot], work[col]
        scale = pow(work[col][col], -1, modulus)
        work[col] = [(value * scale) % modulus for value in work[col]]
        for row in range(n):
            if row == col:
                continue
            factor = work[row][col]
            work[row] = [(a - factor * b) % modulus for a, b in zip(work[row], work[col])]
    return [work[i][-1] for i in range(n)]


def recover(instance: dict) -> tuple[int, list[int], list[int]]:
    states = [int(value) for value in instance["states"]]
    order = int(instance["order"])

    modulus = 0
    for offset in range(len(states) - 2 * order):
        matrix = [[states[offset + i + j] for j in range(order + 1)] for i in range(order + 1)]
        modulus = math.gcd(modulus, abs(determinant(matrix)))
    if modulus.bit_length() != int(instance["modulus_bits"]):
        raise RuntimeError("unexpected determinant GCD; instance violates its published bit length")

    matrix = [states[i:i + order] for i in range(order)]
    target = [states[i + order] for i in range(order)]
    coefficients = solve_square_mod(matrix, target, modulus)

    sequence = states[:]
    for _ in range(int(instance["drop"])):
        known = sum(coefficients[j] * sequence[j - 1] for j in range(1, order))
        previous = (sequence[order - 1] - known) * pow(coefficients[0], -1, modulus) % modulus
        sequence.insert(0, previous)
    return modulus, coefficients, sequence[:order]


def main() -> None:
    instance = load_instance()
    modulus, _, seed = recover(instance)
    plaintext = stream_xor(bytes.fromhex(instance["ciphertext_hex"]), modulus, seed)
    print(plaintext.decode())


if __name__ == "__main__":
    main()
