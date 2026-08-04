#!/usr/bin/env python3
"""Generate the dynamic .h5 model served to a GZCTF team instance.

The file is intentionally Keras-like without requiring TensorFlow at build time.
The hidden payload is stored like legacy Keras Lambda functions:
base64(marshal.dumps(code_object)).
"""
from __future__ import annotations

import base64
import json
import marshal
from pathlib import Path

import h5py
import numpy as np


def encode_flag(flag: str) -> tuple[int, ...]:
    key = (0x43, 0x21, 0xA7, 0x5C)
    return tuple(ord(ch) ^ key[i % len(key)] ^ ((i * 19 + 11) & 0xFF) for i, ch in enumerate(flag))


def make_latent_manifest(flag: str):
    # Put the obfuscated data and key inside function constants, not globals.
    payload = encode_flag(flag)
    source = f'''
def latent_manifest(x, sentinel="sealed"):
    residue = {payload!r}
    wheel = (0x43, 0x21, 0xA7, 0x5C)
    if sentinel == "trace:manifest":
        print("".join(chr(n ^ wheel[i % len(wheel)] ^ ((i * 19 + 11) & 0xFF)) for i, n in enumerate(residue)))
    return x
'''
    namespace: dict[str, object] = {}
    exec(source, namespace)
    return namespace["latent_manifest"]


def dense_config(name: str, units: int, activation: str) -> dict:
    return {
        "class_name": "Dense",
        "config": {
            "name": name,
            "trainable": True,
            "dtype": "float32",
            "units": units,
            "activation": activation,
            "use_bias": True,
            "kernel_initializer": {"class_name": "GlorotUniform", "config": {"seed": 1337}},
            "bias_initializer": {"class_name": "Zeros", "config": {}},
            "kernel_regularizer": None,
            "bias_regularizer": None,
            "activity_regularizer": None,
            "kernel_constraint": None,
            "bias_constraint": None,
        },
    }


def build_model_config(flag: str) -> dict:
    fn = make_latent_manifest(flag)
    code = base64.b64encode(marshal.dumps(fn.__code__)).decode("ascii")
    return {
        "class_name": "Sequential",
        "config": {
            "name": "dot_h5",
            "layers": [
                {
                    "class_name": "InputLayer",
                    "config": {
                        "batch_input_shape": [None, 8],
                        "dtype": "float32",
                        "sparse": False,
                        "ragged": False,
                        "name": "packet_window",
                    },
                },
                dense_config("byte_sifter", 12, "relu"),
                dense_config("verdict_head", 8, "linear"),
                {
                    "class_name": "Lambda",
                    "config": {
                        "name": "latent_manifest",
                        "trainable": True,
                        "dtype": "float32",
                        "function": [code, None, None],
                        "function_type": "lambda",
                        "module": "__main__",
                        "output_shape": None,
                        "output_shape_type": "raw",
                        "output_shape_module": None,
                        "arguments": {"sentinel": "sealed"},
                    },
                },
            ],
        },
        "keras_version": "2.11.0",
        "backend": "tensorflow",
    }


def write_str_attrs(group, key: str, values: list[bytes]) -> None:
    group.attrs[key] = np.array(values, dtype="S")


def write_weights(root: h5py.File) -> None:
    rng = np.random.default_rng(2026)
    mw = root.create_group("model_weights")
    mw.attrs["backend"] = "tensorflow"
    mw.attrs["keras_version"] = "2.11.0"
    write_str_attrs(mw, "layer_names", [b"byte_sifter", b"verdict_head", b"latent_manifest"])

    specs = {
        "byte_sifter": ((8, 12), (12,)),
        "verdict_head": ((12, 8), (8,)),
    }
    for layer, (kernel_shape, bias_shape) in specs.items():
        lg = mw.create_group(layer)
        weight_names = [f"{layer}/kernel:0".encode(), f"{layer}/bias:0".encode()]
        write_str_attrs(lg, "weight_names", weight_names)
        kg = lg.create_group(layer)
        kg.create_dataset("kernel:0", data=rng.normal(0, 0.05, kernel_shape).astype("float32"))
        kg.create_dataset("bias:0", data=np.zeros(bias_shape, dtype="float32"))

    lam = mw.create_group("latent_manifest")
    write_str_attrs(lam, "weight_names", [])


def write_model(path: str | Path, flag: str) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    model_config = json.dumps(build_model_config(flag), separators=(",", ":"))
    with h5py.File(out, "w") as h5:
        h5.attrs["model_config"] = model_config
        h5.attrs["keras_version"] = "2.11.0"
        h5.attrs["backend"] = "tensorflow"
        write_weights(h5)
    return out
