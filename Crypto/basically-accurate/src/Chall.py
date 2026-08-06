#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import secrets
import socketserver

from Crypto.Cipher import AES
from Crypto.Util import Counter

FLAG = (os.environ.get("GZCTF_FLAG") or os.environ.get("FLAG") or "HIBCHB26{th3_sp00n_p4ss3d_q4_but_f41l3d_lunch_l0c4l}").encode()
N = int(os.environ.get("N", "28"))
M = int(os.environ.get("M", "72"))
Q = int(os.environ.get("Q", "4093"))
ERROR_BOUND = int(os.environ.get("ERROR_BOUND", "1"))
PORT = int(os.environ.get("CTF_PORT") or os.environ.get("PORT", "31339"))


def derive_key(secret: list[int]) -> bytes:
    material = ",".join(map(str, secret)).encode()
    return hashlib.sha256(material).digest()


def make_instance() -> dict:
    matrix = [[secrets.randbelow(Q) for _ in range(N)] for _ in range(M)]
    secret = [secrets.choice((-1, 0, 1)) for _ in range(N)]
    error = [secrets.choice(tuple(range(-ERROR_BOUND, ERROR_BOUND + 1))) for _ in range(M)]
    vector = [
        (sum(a * s for a, s in zip(row, secret)) + e) % Q
        for row, e in zip(matrix, error)
    ]

    nonce = secrets.token_bytes(8)
    counter = Counter.new(64, prefix=nonce)
    ciphertext = AES.new(derive_key(secret), AES.MODE_CTR, counter=counter).encrypt(FLAG)

    return {
        "A": matrix,
        "b": vector,
        "nonce_hex": nonce.hex(),
        "ciphertext_hex": ciphertext.hex(),
    }


class Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        self.wfile.write(json.dumps(make_instance()).encode() + b"\n")
        self.wfile.flush()


if __name__ == "__main__":
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("0.0.0.0", PORT), Handler) as server:
        server.serve_forever()
