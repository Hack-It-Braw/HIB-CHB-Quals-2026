#!/usr/bin/env python3
"""Static solver for the .h5 dynamic-container challenge.

Usage:
  python solve.py spectral_oracle.h5
  python solve.py http://HOST:PORT/download/spectral_oracle.h5
"""
from __future__ import annotations

import base64
import json
import marshal
import sys
import tempfile
import types
import urllib.request
from pathlib import Path

import h5py


def fetch_if_url(target: str) -> Path:
    if target.startswith(("http://", "https://")):
        fd, name = tempfile.mkstemp(suffix=".h5")
        Path(name).unlink(missing_ok=True)
        with urllib.request.urlopen(target, timeout=15) as resp, open(name, "wb") as out:
            out.write(resp.read())
        return Path(name)
    return Path(target)


def read_model_config(path: Path) -> dict:
    with h5py.File(path, "r") as h5:
        raw = h5.attrs["model_config"]
    if isinstance(raw, bytes):
        raw = raw.decode()
    return json.loads(raw)


def find_lambda_layer(config: dict) -> dict:
    for layer in config["config"]["layers"]:
        if layer.get("class_name") == "Lambda":
            return layer
    raise RuntimeError("No Lambda layer found")


def walk_code_objects(code: types.CodeType):
    yield code
    for item in code.co_consts:
        if isinstance(item, types.CodeType):
            yield from walk_code_objects(item)


def recover_flag_from_code(code: types.CodeType) -> str:
    tuples: list[tuple[int, ...]] = []
    for co in walk_code_objects(code):
        for const in co.co_consts:
            if isinstance(const, tuple) and all(isinstance(x, int) and 0 <= x <= 255 for x in const):
                tuples.append(const)

    data = max((t for t in tuples if len(t) > 10), key=len)
    key = min((t for t in tuples if 2 <= len(t) <= 8), key=len)

    return "".join(chr(n ^ key[i % len(key)] ^ ((i * 19 + 11) & 0xFF)) for i, n in enumerate(data))


def main(argv: list[str]) -> int:
    target = argv[1] if len(argv) > 1 else "spectral_oracle.h5"
    model_path = fetch_if_url(target)
    config = read_model_config(model_path)
    lambda_layer = find_lambda_layer(config)
    encoded_code = lambda_layer["config"]["function"][0]
    code = marshal.loads(base64.b64decode(encoded_code))
    print(recover_flag_from_code(code))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
