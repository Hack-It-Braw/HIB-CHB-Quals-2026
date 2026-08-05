#!/usr/bin/env python3
"""Directional temporal correlation solver for the RDK challenges.

Works from the shipped artifact alone: the .zip of PNG frames, or an unpacked
directory. Nothing here knows the flag, the mask, or the motion vector.

The attack: shift frame t by a candidate block vector v, AND it with frame
t+1, accumulate over all frames.

    inside mask, correct v : p * (c + (1-c) * p)
    elsewhere              : p * p
    contrast ratio         : 1 + c * (1 - p) / p

At p = 0.10, c = 0.30 that is a 3.7x contrast, which is trivially recoverable
over a few hundred frames even though no single frame - and no average of them
- contains anything at all.

Usage:
    python3 solve.py <archive.zip | frame dir> [--out out] [--chunks N]
"""

from __future__ import annotations

import argparse
import os
import struct
import sys
import zipfile
import zlib

import numpy as np

CANDIDATES = [
    (1, 0), (-1, 0), (0, 1), (0, -1),
    (1, 1), (1, -1), (-1, 1), (-1, -1),
    (2, 0), (-2, 0), (0, 2), (0, -2),
]


# --------------------------------------------------------------------------- io

def _read_png(path: str) -> np.ndarray:
    with open(path, "rb") as fh:
        return _decode_png(fh.read(), path)


def _decode_png(data: bytes, path: str = "<bytes>") -> np.ndarray:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG")
    pos, idat, hdr = 8, b"", None
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        tag = data[pos + 4 : pos + 8]
        if tag == b"IHDR":
            hdr = struct.unpack(">IIBBBBB", data[pos + 8 : pos + 8 + length])
        elif tag == b"IDAT":
            idat += data[pos + 8 : pos + 8 + length]
        pos += 12 + length
    w, h, depth, ctype = hdr[0], hdr[1], hdr[2], hdr[3]
    raw = zlib.decompress(idat)
    if (depth, ctype) != (1, 0):
        from PIL import Image  # fall back for anything we did not emit ourselves

        return np.asarray(Image.open(path).convert("1"), dtype=bool)
    stride = (w + 7) // 8
    rows = np.frombuffer(raw, dtype=np.uint8).reshape(h, stride + 1)
    return np.unpackbits(rows[:, 1:], axis=1)[:, :w].astype(bool)


def _detect_block_size(frame: np.ndarray, max_b: int = 16) -> int:
    """Largest B such that the image is constant over every BxB tile."""
    h, w = frame.shape
    best = 1
    for b in range(2, max_b + 1):
        if h % b or w % b:
            continue
        tiles = frame.reshape(h // b, b, w // b, b)
        if (tiles.all(axis=(1, 3)) | ~tiles.any(axis=(1, 3))).all():
            best = b
    return best


def _to_blocks(px: np.ndarray, block_size: int | None) -> tuple[np.ndarray, int]:
    b = block_size or _detect_block_size(px[0])
    n, hp, wp = px.shape
    return px.reshape(n, hp // b, b, wp // b, b)[:, :, 0, :, 0], b


def load(path: str, block_size: int | None = None) -> tuple[np.ndarray, dict]:
    """Return (frames, info) at BLOCK resolution.

    Takes the shipped .zip directly, an unpacked directory, or any directory
    with the frames one level down.
    """
    if os.path.isfile(path) and zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            names = sorted(n for n in zf.namelist() if n.lower().endswith(".png"))
            if not names:
                raise SystemExit(f"{path}: archive contains no PNG frames")
            px = np.stack([_decode_png(zf.read(n), n) for n in names])
        frames, b = _to_blocks(px, block_size)
        return frames, dict(fmt="zip", block=b, files=len(names))

    if os.path.isdir(path):
        files = sorted(f for f in os.listdir(path) if f.lower().endswith(".png"))
        if not files:
            subs = [d for d in sorted(os.listdir(path)) if os.path.isdir(os.path.join(path, d))]
            if len(subs) == 1:
                return load(os.path.join(path, subs[0]), block_size)
            raise SystemExit(f"{path}: no PNG frames found")
        px = np.stack([_read_png(os.path.join(path, f)) for f in files])
        frames, b = _to_blocks(px, block_size)
        return frames, dict(fmt="png", block=b, files=len(files))

    raise SystemExit(f"{path}: expected a .zip archive or a directory of PNG frames")


# ---------------------------------------------------------------------- analysis

def accumulate(frames: np.ndarray, v: tuple[int, int]) -> np.ndarray:
    """sum_t frame[t+1] & roll(frame[t], v), normalised by n * p^2."""
    a = frames[:-1].astype(np.uint8)
    b = frames[1:].astype(np.uint8)
    shifted = np.roll(a, shift=(v[1], v[0]), axis=(1, 2))
    acc = (shifted & b).sum(axis=0).astype(np.float64)
    p = float(frames.mean())
    return acc / max(len(a) * p * p, 1e-12)


def box_filter(m: np.ndarray, k: int = 3) -> np.ndarray:
    """Circular box average - the field is toroidal, so wrap is correct."""
    out = np.zeros_like(m)
    r = k // 2
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out += np.roll(m, shift=(dy, dx), axis=(0, 1))
    return out / (k * k)


def save_heatmap(path: str, m: np.ndarray, scale: int = 4) -> None:
    from PIL import Image

    lo, hi = np.percentile(m, 1), np.percentile(m, 99)
    norm = np.clip((m - lo) / max(hi - lo, 1e-12), 0, 1)
    # The flag occupies a minority of the grid; orient so text is bright.
    if (norm > 0.5).mean() > 0.5:
        norm = 1.0 - norm
    img = Image.fromarray((norm * 255).astype(np.uint8), mode="L")
    img = img.resize((m.shape[1] * scale, m.shape[0] * scale), Image.NEAREST)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    img.save(path)


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    a = a.ravel() - a.mean()
    b = b.ravel() - b.mean()
    d = np.linalg.norm(a) * np.linalg.norm(b)
    return float(a @ b / d) if d > 1e-12 else 0.0


def detect_chunks(frames: np.ndarray, v: tuple[int, int], max_chunks: int = 6) -> int:
    """Count flag segments by looking for where the correlation map changes.

    Split the run into short windows, build a map per window, and correlate
    consecutive windows. Windows inside one chunk share a mask and correlate;
    windows straddling a chunk boundary do not.
    """
    n_win = 24
    win = len(frames) // n_win
    if win < 8:
        return 1
    maps = [accumulate(frames[i * win : (i + 1) * win + 1], v) for i in range(n_win)]
    maps = [box_filter(m) for m in maps]
    link = np.array([_corr(maps[i], maps[i + 1]) for i in range(n_win - 1)])
    if link.max() <= 0:
        return 1
    # Boundaries are dips in the linkage profile. Judge them against the
    # profile's own spread rather than a fixed fraction of its peak: the
    # absolute linkage level swings with coherence (~0.68 on the easy tier,
    # ~0.20 on the hard one), so any fixed fraction is wrong for one of them.
    # The floor keeps a near-flat profile - a single chunk - from tripping.
    med = float(np.median(link))
    mad = float(np.median(np.abs(link - med)))
    thresh = med - max(3.0 * mad, 0.15 * abs(med))
    boundaries = [i for i, val in enumerate(link) if val < thresh]
    # Collapse adjacent indices into one boundary each.
    groups, prev = 0, -99
    for i in boundaries:
        if i != prev + 1:
            groups += 1
        prev = i
    return max(1, min(max_chunks, groups + 1))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", help="shipped .zip archive, or a directory of PNG frames")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
    ap.add_argument("--chunks", type=int, default=0, help="0 = auto-detect")
    ap.add_argument("--block-size", type=int, default=None)
    ap.add_argument("--filter", type=int, default=3, help="box filter width in blocks")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    frames, info = load(a.path, a.block_size)
    n, h, w = frames.shape
    p = float(frames.mean())
    log = (lambda *x: None) if a.quiet else print
    log(f"[load] {info['fmt']} {w}x{h} blocks, {n} frames, block={info['block']}px, density={p:.4f}")

    # 1. Which direction carries the signal?
    scores = {}
    for v in CANDIDATES:
        scores[v] = float(box_filter(accumulate(frames, v), a.filter).var())
    best = max(scores, key=scores.get)
    log("[sweep] spatial variance of the accumulated overlap map:")
    for v in sorted(scores, key=scores.get, reverse=True):
        log(f"          v={str(v):>9}  var={scores[v]:.5f}{'   <-- best' if v == best else ''}")
    log(f"[sweep] best vector {best}")

    os.makedirs(a.out, exist_ok=True)
    for v in CANDIDATES:
        save_heatmap(os.path.join(a.out, f"sweep_v{v[0]:+d}{v[1]:+d}.png"),
                     box_filter(accumulate(frames, v), a.filter))

    # 2. The flag is chunked in time; superimposing all chunks gives mush.
    chunks = a.chunks or detect_chunks(frames, best)
    log(f"[chunks] {'forced' if a.chunks else 'detected'} {chunks} segment(s)")

    per = n // chunks
    maps = []
    for i in range(chunks):
        seg = frames[i * per : (i + 1) * per if i < chunks - 1 else n]
        m = box_filter(accumulate(seg, best), a.filter)
        maps.append(m)
        out = os.path.join(a.out, f"chunk{i}.png")
        save_heatmap(out, m, scale=max(2, 900 // w))
        hi, lo = np.percentile(m, 99), np.percentile(m, 50)
        log(f"[chunk {i}] frames {i*per}..{len(seg)+i*per-1} -> {out}  (contrast {hi/max(lo,1e-9):.2f}x)")

    stacked = np.concatenate([np.pad(m, ((2, 2), (0, 0)), constant_values=m.mean()) for m in maps])
    save_heatmap(os.path.join(a.out, "flag.png"), stacked, scale=max(2, 900 // w))
    log(f"[done] all chunks stacked -> {os.path.join(a.out, 'flag.png')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
