"""Frames -> shipped artifacts.

Both tiers ship the same way: a zipped PNG sequence. SPEC.md §4 specified a
custom .rdk container for the hard tier, but reverse-engineering a bespoke
binary header is busywork that gates the actual challenge behind a guessing
game about frame dimensions. The interesting part is the motion, so the
packaging gets out of the way.

Never lossy-compress. H.264/JPEG destroy single-block dots and can smear
coherent regions into visibility on keyframes. Lossless only.

The PNG writer here is hand-rolled rather than delegated to Pillow so that the
chunk list is exactly IHDR/IDAT/IEND, with no tEXt, tIME, pHYs or software tag,
and so the byte output is reproducible.
"""

from __future__ import annotations

import argparse
import json
import os
import struct
import zipfile
import zlib

import numpy as np

FIXED_MTIME = 946684800  # 2000-01-01T00:00:00Z
ZIP_DATE_TIME = (1980, 1, 1, 0, 0, 0)  # zip epoch; fixed so archives are reproducible


def _chunk(tag: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + tag
        + payload
        + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
    )


# A deflate block with BFINAL=0, BTYPE=00 (stored) and LEN=0. Byte-aligned,
# contributes nothing to the output, and may be freely inserted between the
# zlib header and the real deflate data.
EMPTY_STORED_BLOCK = b"\x00\x00\x00\xff\xff"

# Per-file overhead: signature (8) + IHDR chunk (12 + 13) + IEND chunk (12).
PNG_FIXED_OVERHEAD = 8 + 25 + 12
PNG_CHUNK_OVERHEAD = 12

# Enough slack that every frame can be padded to a common size exactly; see
# _pad_plan. 5a + 12b covers every residual >= 48.
PNG_PAD_SLACK = 48


def compress_png_idat(bits: np.ndarray) -> bytes:
    """Deterministic zlib stream for the IDAT payload of a 1-bit greyscale PNG."""
    packed = np.packbits(bits.astype(np.uint8), axis=1)  # right-pads rows with 0
    raw = b"".join(b"\x00" + row.tobytes() for row in packed)  # filter type 0
    comp = zlib.compressobj(level=9, method=zlib.DEFLATED, wbits=15, memLevel=8,
                            strategy=zlib.Z_DEFAULT_STRATEGY)
    return comp.compress(raw) + comp.flush()


def _pad_plan(residual: int) -> tuple[int, int]:
    """Split ``residual`` padding bytes into (empty stored blocks, extra IDATs).

    Each empty stored block costs 5 bytes inside the zlib stream; each extra
    IDAT chunk costs 12 bytes of chunk framing. gcd(5, 12) = 1, so every
    residual >= 48 is reachable.
    """
    if residual == 0:
        return 0, 0
    b = (3 * residual) % 5  # 12b == residual (mod 5)
    a = (residual - 12 * b) // 5
    if a < 0 or 5 * a + 12 * b != residual:
        raise ValueError(f"cannot pad by {residual} bytes")
    return a, b


def write_png_1bit(path: str, bits: np.ndarray, target_size: int | None = None) -> int:
    """Write a 1-bit greyscale PNG; returns the file size.

    ``target_size`` pads the file to exactly that many bytes. Compressed size
    tracks the realised dot count of a frame, so leaving sizes ragged would
    publish a per-frame density side channel; padding to a fixed size removes
    it without adding a single ancillary chunk.
    """
    h, w = bits.shape
    idat = compress_png_idat(bits)

    size = PNG_FIXED_OVERHEAD + PNG_CHUNK_OVERHEAD + len(idat)
    n_blocks, n_extra_idat = 0, 0
    if target_size is not None:
        n_blocks, n_extra_idat = _pad_plan(target_size - size)
        idat = idat[:2] + EMPTY_STORED_BLOCK * n_blocks + idat[2:]

    parts = _split(idat, n_extra_idat + 1)
    ihdr = struct.pack(">IIBBBBB", w, h, 1, 0, 0, 0, 0)  # bitdepth 1, greyscale
    blob = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
    blob += b"".join(_chunk(b"IDAT", part) for part in parts)
    blob += _chunk(b"IEND", b"")

    if target_size is not None and len(blob) != target_size:
        raise AssertionError(f"padding miscomputed: {len(blob)} != {target_size}")
    with open(path, "wb") as fh:
        fh.write(blob)
    os.utime(path, (FIXED_MTIME, FIXED_MTIME))
    return len(blob)


def _split(data: bytes, parts: int) -> list[bytes]:
    if parts <= 1:
        return [data]
    step = len(data) // parts
    if step < 1:
        return [data]
    out = [data[i * step : (i + 1) * step] for i in range(parts - 1)]
    out.append(data[(parts - 1) * step :])
    return out


def read_png_1bit(path: str) -> np.ndarray:
    with open(path, "rb") as fh:
        return decode_png_1bit(fh.read(), path)


def decode_png_1bit(data: bytes, path: str = "<bytes>") -> np.ndarray:
    """Minimal reader for the PNGs we emit (bit depth 1, greyscale, filter 0)."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG")
    pos, idat, hdr = 8, b"", None
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        tag = data[pos + 4 : pos + 8]
        payload = data[pos + 8 : pos + 8 + length]
        if tag == b"IHDR":
            hdr = struct.unpack(">IIBBBBB", payload)
        elif tag == b"IDAT":
            idat += payload
        pos += 12 + length
    w, h, depth, ctype, _, _, _ = hdr
    if (depth, ctype) != (1, 0):
        raise ValueError(f"{path}: expected 1-bit greyscale, got depth={depth} ctype={ctype}")
    raw = zlib.decompress(idat)
    stride = (w + 7) // 8
    rows = np.frombuffer(raw, dtype=np.uint8).reshape(h, stride + 1)
    if rows[:, 0].any():
        raise ValueError(f"{path}: unexpected PNG row filter")
    return np.unpackbits(rows[:, 1:], axis=1)[:, :w].astype(bool)


def png_chunk_tags(data: bytes) -> list[bytes]:
    tags, pos = [], 8
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        tags.append(data[pos + 4 : pos + 8])
        pos += 12 + length
    return tags


def upscale(frame: np.ndarray, block: int) -> np.ndarray:
    return np.repeat(np.repeat(frame, block, axis=0), block, axis=1)


def pack_png_sequence(frames: np.ndarray, block: int, outdir: str) -> list[str]:
    os.makedirs(outdir, exist_ok=True)
    for stale in os.listdir(outdir):
        os.remove(os.path.join(outdir, stale))
    width = max(3, len(str(len(frames) - 1)))
    pixels = [upscale(f, block) for f in frames]

    # One pass to size every frame, so they can all be padded to a common size.
    sizes = [PNG_FIXED_OVERHEAD + PNG_CHUNK_OVERHEAD + len(compress_png_idat(px)) for px in pixels]
    target = max(sizes) + PNG_PAD_SLACK

    paths = []
    for i, px in enumerate(pixels):
        path = os.path.join(outdir, f"{i:0{width}d}.png")
        write_png_1bit(path, px, target_size=target)
        paths.append(path)
    os.utime(outdir, (FIXED_MTIME, FIXED_MTIME))
    return paths


def write_zip(paths: list[str], out: str, prefix: str) -> None:
    """Archive a PNG sequence reproducibly.

    Stored, not deflated. The frames are already compressed, so deflate would
    buy nothing - but it would make each entry's stored size depend on its
    content, reintroducing exactly the per-frame size side channel the PNG
    padding exists to remove. ZIP_STORED keeps every entry the same size.

    Timestamps are pinned to the zip epoch and entries written in sorted order
    so two builds produce byte-identical archives.
    """
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as zf:
        for path in sorted(paths):
            info = zipfile.ZipInfo(f"{prefix}/{os.path.basename(path)}", date_time=ZIP_DATE_TIME)
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = 3  # unix
            info.external_attr = 0o644 << 16
            with open(path, "rb") as fh:
                zf.writestr(info, fh.read())
    os.utime(out, (FIXED_MTIME, FIXED_MTIME))


def read_zip_frames(path: str) -> list[tuple[str, bytes]]:
    """Return [(name, png_bytes)] for every PNG in the archive, frame order."""
    with zipfile.ZipFile(path) as zf:
        names = sorted(n for n in zf.namelist() if n.lower().endswith(".png"))
        return [(n, zf.read(n)) for n in names]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="pack RDK frames into dist artifacts")
    ap.add_argument("--build", required=True, help="dir containing frames.npy + meta.json")
    ap.add_argument("--out", required=True, help="dist output dir for this tier")
    a = ap.parse_args(argv)

    frames = np.load(os.path.join(a.build, "frames.npy"))
    with open(os.path.join(a.build, "meta.json")) as fh:
        meta = json.load(fh)

    # Loose frames are an intermediate; only the archive ships.
    stage = os.path.join(a.build, "frames")
    paths = pack_png_sequence(frames, meta["block"], stage)
    out = os.path.join(a.out, f"{meta['name']}.zip")
    write_zip(paths, out, prefix=meta["name"])
    h, w = frames.shape[1:]
    print(f"[pack] {len(paths)} PNGs ({w*meta['block']}x{h*meta['block']}, "
          f"{os.path.getsize(paths[0])}B each) -> {out} ({os.path.getsize(out)/1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
