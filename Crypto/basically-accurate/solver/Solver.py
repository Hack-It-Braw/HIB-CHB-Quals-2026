#!/usr/bin/env python3
"""Solver for Basically Accurate.

Usage:
    python3 Solver.py HOST PORT
    python3 Solver.py path/to/constellation.json

Requires: fpylll, pycryptodome
"""
from __future__ import annotations

import hashlib
import json
import runpy
import socket
import sys
from pathlib import Path

from Crypto.Cipher import AES
from Crypto.Util import Counter
from fpylll import CVP, LLL, IntegerMatrix

DEFAULT_Q = 4093


def center(x: int, q: int) -> int:
    x %= q
    return x - q if x > q // 2 else x


def inv_mod(a: int, q: int) -> int:
    return pow(a % q, -1, q)


def mat_inv_mod(M: list[list[int]], q: int) -> list[list[int]]:
    n = len(M)
    A = [[x % q for x in row] + [1 if i == j else 0 for j in range(n)] for i, row in enumerate(M)]
    for col in range(n):
        pivot = None
        for r in range(col, n):
            if A[r][col] % q:
                pivot = r
                break
        if pivot is None:
            raise ValueError("singular matrix")
        A[col], A[pivot] = A[pivot], A[col]
        inv = inv_mod(A[col][col], q)
        A[col] = [(v * inv) % q for v in A[col]]
        for r in range(n):
            if r == col:
                continue
            factor = A[r][col] % q
            if factor:
                A[r] = [(A[r][c] - factor * A[col][c]) % q for c in range(2 * n)]
    return [row[n:] for row in A]


def matmul(A: list[list[int]], B: list[list[int]], q: int) -> list[list[int]]:
    rows, inner, cols = len(A), len(B), len(B[0])
    return [[sum(A[i][k] * B[k][j] for k in range(inner)) % q for j in range(cols)] for i in range(rows)]


def independent_row_indices(A: list[list[int]], q: int, n: int) -> list[int]:
    """Pick n linearly independent rows modulo q."""
    pivots: list[int] = []
    echelon: list[list[int]] = []
    selected: list[int] = []

    for idx, row in enumerate(A):
        v = [x % q for x in row]
        for pivot, basis in zip(pivots, echelon):
            if v[pivot]:
                factor = v[pivot]
                v = [(v[c] - factor * basis[c]) % q for c in range(n)]
        pivot = next((i for i, x in enumerate(v) if x % q), None)
        if pivot is None:
            continue
        inv = inv_mod(v[pivot], q)
        v = [(x * inv) % q for x in v]
        pivots.append(pivot)
        echelon.append(v)
        selected.append(idx)
        if len(selected) == n:
            return selected
    raise RuntimeError("A does not contain enough independent rows")


def recover_secret(obj: dict) -> list[int]:
    A = [[int(x) for x in row] for row in obj["A"]]
    b = [int(x) for x in obj["b"]]
    q = int(obj.get("q", DEFAULT_Q))
    m = int(obj.get("m", len(A)))
    n = int(obj.get("n", len(A[0])))

    top = independent_row_indices(A, q, n)
    rest = [i for i in range(m) if i not in set(top)]
    order = top + rest
    A_perm = [A[i] for i in order]
    b_perm = [b[i] for i in order]

    A1 = [row[:] for row in A_perm[:n]]
    A2 = [row[:] for row in A_perm[n:]]
    invA1 = mat_inv_mod(A1, q)
    C = matmul(A2, invA1, q)

    B = IntegerMatrix(m, m)
    for j in range(n):
        B[j, j] = 1
        for r in range(m - n):
            B[j, n + r] = center(C[r][j], q)
    for r in range(m - n):
        B[n + r, n + r] = q

    target = [center(x, q) for x in b_perm]
    LLL.reduction(B)
    closest = CVP.closest_vector(B, target)

    top_coords = [int(closest[i]) % q for i in range(n)]
    s = []
    for i in range(n):
        val = sum(invA1[i][j] * top_coords[j] for j in range(n)) % q
        s.append(center(val, q))

    if not all(x in (-1, 0, 1) for x in s):
        raise RuntimeError("recovered vector is not small; try stronger reduction")
    return s


def decrypt_flag(obj: dict, s: list[int]) -> bytes:
    key_material = ",".join(map(str, s)).encode()
    key = hashlib.sha256(key_material).digest()
    nonce = bytes.fromhex(obj["nonce_hex"])
    ct = bytes.fromhex(obj["ciphertext_hex"])
    ctr = Counter.new(64, prefix=nonce)
    return AES.new(key, AES.MODE_CTR, counter=ctr).decrypt(ct)


def load_remote(host: str, port: int) -> dict:
    with socket.create_connection((host, port), timeout=30) as sock:
        chunks = []
        while True:
            data = sock.recv(65536)
            if not data:
                break
            chunks.append(data)
    return json.loads(b"".join(chunks).decode())


def load_instance(path: Path) -> dict:
    if path.suffix == ".py":
        ns = runpy.run_path(str(path))
        return ns["INSTANCE"]
    return json.loads(path.read_text())


def main() -> None:
    if len(sys.argv) == 3:
        obj = load_remote(sys.argv[1], int(sys.argv[2]))
    elif len(sys.argv) == 2:
        obj = load_instance(Path(sys.argv[1]))
    else:
        raise SystemExit("usage: python3 Solver.py HOST PORT | path/to/constellation.json")

    s = recover_secret(obj)
    pt = decrypt_flag(obj, s)
    print(pt.decode(errors="replace"))


if __name__ == "__main__":
    main()
