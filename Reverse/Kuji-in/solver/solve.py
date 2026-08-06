#!/usr/bin/env python3
"""Automated solver for the "Kuji-In" challenge.

Works from dist/ alone -- the stripped binary plus the sample renders. It never looks
at src/, and it never needs the flag.

    1. carve the four 256x256 PNGs out of the binary's .rodata
    2. split each into a 2x2 grid of 128x128 hands (hand i -> byte i, LSB first)
    3. fit each hand's rotation from the palm, which is the one value-independent
       landmark in the picture
    4. probe each finger past the reach of a bent one; extended = 1
    5. re-render the recovered u32 with a reference renderer and demand an exact
       pixel match, correcting up to 2 misread bits if the CV slipped
    6. assemble the flag and make the binary itself confirm it

Usage:  python3 solve.py [path/to/dist]
"""
import io
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from itertools import combinations

import numpy as np
from PIL import Image
from scipy import ndimage

HAND = 128
GRID = HAND * 2
PNG_SIG = b"\x89PNG\r\n\x1a\n"

# Hand geometry, in hand-local units where the 128px tile spans 1.0 and +y is down.
PALM_CX, PALM_CY = 0.0, 0.20
PALM_HW, PALM_HH, PALM_R = 0.22, 0.16, 0.08
THUMB_ANGLE = math.radians(-42.0)
FINGER_ANGLES = [math.radians(a) for a in (-7.0, -4.5, -2.0, 0.0, 2.0, 4.5, 7.0)]

# Probe distances along each finger axis. A bent finger (length <= 0.0896) plus its
# cap radius (0.0275) and stroke (0.025) reaches at most ~0.142 from its base, even
# with the maximum +-0.02 positional wiggle; the shortest extended finger reaches
# ~0.29. Probing at 0.20/0.23 sits comfortably in that gap.
PROBE_S = (0.20, 0.23)
PROBE_LATERAL = (-1, 0, 1)      # px, perpendicular to the finger axis
THUMB_SCALE = 0.65              # the thumb is rendered at 0.65x finger length

MAX_HAMMING = 2                 # 1 + 32 + 496 candidates per chunk

PREFIX = b"HIBCHB26{"


# ---------------------------------------------------------------- carving

def carve_pngs(binary_path):
    """Every PNG embedded in the binary, in file order.

    The signature alone is not enough: lodepng carries its own copy of the magic for
    the decoder's header check, so hits are validated by requiring a 13-byte IHDR.
    """
    data = open(binary_path, "rb").read()
    out, i = [], 0
    while True:
        i = data.find(PNG_SIG, i)
        if i < 0:
            break
        if data[i + 12:i + 16] != b"IHDR" or struct.unpack(">I", data[i + 8:i + 12])[0] != 13:
            i += 1
            continue
        p = i + 8
        while p + 8 <= len(data):
            length = struct.unpack(">I", data[p:p + 4])[0]
            ctype = data[p + 4:p + 8]
            p += 8 + length + 4          # length + type + payload + CRC
            if ctype == b"IEND":
                break
        out.append(data[i:p])
        i = p
    return out


# ---------------------------------------------------------------- geometry

def nominal_digits():
    """Base point and angle of the 8 digits, ignoring the per-value wiggle.

    The wiggle is <= 0.05 rad and <= 0.02 in position and is derived from a hash of
    the whole u32, so it cannot be known before the value is; the probe window is wide
    enough to absorb it.
    """
    digits = []
    angles = [THUMB_ANGLE] + FINGER_ANGLES
    for i in range(8):
        angle = angles[i]
        if i == 0:
            bx, by = PALM_CX - PALM_HW, PALM_CY + 0.02
        else:
            t = (i - 1) / 6.0
            bx = PALM_CX + (t - 0.5) * PALM_HW * 1.8
            d = i - 3
            y_drop = abs(d) * 0.025 if d < 0 else d * 0.005
            if i == 7:
                y_drop += 0.04
            by = PALM_CY - PALM_HH + y_drop
        digits.append((bx, by, angle))
    return digits


DIGITS = nominal_digits()


def palm_sdf(x, y):
    px = np.abs(x - PALM_CX) - PALM_HW + PALM_R
    py = np.abs(y - PALM_CY) - PALM_HH + PALM_R
    outside = np.sqrt(np.maximum(px, 0) ** 2 + np.maximum(py, 0) ** 2) - PALM_R
    inside = np.minimum(np.maximum(px, py), 0) - PALM_R
    return np.where((px > 0) | (py > 0), outside, inside)


def _build_palm_probes():
    """Two point sets used to fit the rotation.

    INSIDE: well within the palm, so it is opaque at the true angle.
    OUTSIDE: a collar hugging the palm's lower edge. Nothing is ever drawn there --
    the fingers leave from the top and the thumb's spread stops above y=0.29 -- so it
    is transparent at the true angle and starts eating the palm as soon as the angle
    is wrong. That asymmetry is what makes the fit sharp.
    """
    g = np.linspace(-0.5, 0.5, 257)
    X, Y = np.meshgrid(g, g)
    D = palm_sdf(X, Y)
    inside = D < -0.02
    collar = (D > 0.035) & (D < 0.075) & (Y > 0.29)
    return (np.stack([X[inside], Y[inside]], 1),
            np.stack([X[collar], Y[collar]], 1))


PALM_IN, PALM_OUT = _build_palm_probes()


def sample_local(mask, pts, theta):
    """Sample the mask at hand-local points rotated into image space."""
    c, s = math.cos(theta), math.sin(theta)
    x = pts[:, 0] * c - pts[:, 1] * s
    y = pts[:, 0] * s + pts[:, 1] * c
    ix = np.rint((x + 0.5) * HAND - 0.5).astype(int)
    iy = np.rint((y + 0.5) * HAND - 0.5).astype(int)
    ok = (ix >= 0) & (ix < HAND) & (iy >= 0) & (iy < HAND)
    out = np.zeros(len(pts), bool)
    out[ok] = mask[iy[ok], ix[ok]]
    return out


def coarse_theta(mask):
    """Rough angle from the palm's position.

    The palm is the fattest part of the drawing, so thresholding the distance
    transform isolates it (mostly -- a fan of extended fingers survives too, which is
    why this is only a starting point). The palm sits at local (0, 0.20), so the
    direction from the tile centre to its centroid gives the angle outright, with no
    180-degree ambiguity to resolve.
    """
    dist = ndimage.distance_transform_edt(mask)
    core = dist > 7.0
    lab, n = ndimage.label(core)
    if n == 0:
        return 0.0
    sizes = ndimage.sum(core, lab, range(1, n + 1))
    core = lab == (int(np.argmax(sizes)) + 1)
    ys, xs = np.nonzero(core)
    cx = (xs.mean() + 0.5) / HAND - 0.5
    cy = (ys.mean() + 0.5) / HAND - 0.5
    return math.atan2(-cx, cy)


def fit_theta(mask, span_deg=30.0, step_deg=0.25):
    """Refine the angle by fitting the palm. Accurate to well under a degree."""
    th0 = coarse_theta(mask)
    span, step = math.radians(span_deg), math.radians(step_deg)
    cands = np.arange(th0 - span, th0 + span + 1e-9, step)
    scores = np.array([sample_local(mask, PALM_IN, t).mean()
                       + (~sample_local(mask, PALM_OUT, t)).mean() for t in cands])
    # The score saturates over a plateau of angles that all fit; its midpoint is the
    # unbiased estimate, whereas argmax would sit on whichever edge came first.
    return float(cands[scores >= scores.max() - 1e-9].mean())


def read_hand(mask, theta):
    """Recover one byte. Thumb = bit 7, fingers left-to-right = bits 6..0."""
    bits = 0
    margins = []
    for i, (bx, by, angle) in enumerate(DIGITS):
        dists = [s * THUMB_SCALE for s in PROBE_S] if i == 0 else PROBE_S
        hits = []
        for s in dists:
            hx = bx + s * math.sin(angle)
            hy = by - s * math.cos(angle)
            x = hx * math.cos(theta) - hy * math.sin(theta)
            y = hx * math.sin(theta) + hy * math.cos(theta)
            px = (x + 0.5) * HAND - 0.5
            py = (y + 0.5) * HAND - 0.5
            nx, ny = math.cos(angle + theta), math.sin(angle + theta)
            for dl in PROBE_LATERAL:
                ix = int(round(px + dl * nx))
                iy = int(round(py + dl * ny))
                hits.append(bool(mask[iy, ix]) if 0 <= ix < HAND and 0 <= iy < HAND else False)
        frac = sum(hits) / len(hits)
        if frac > 0.5:
            bits |= 1 << (7 - i)
        margins.append(abs(frac - 0.5))
    return bits, margins


def read_u32(png_bytes):
    """Read a whole 2x2 grid: hand i holds byte i of the u32, LSB top-left."""
    rgba = np.array(Image.open(io.BytesIO(png_bytes)).convert("RGBA"))
    if rgba.shape[:2] != (GRID, GRID):
        raise SystemExit(f"unexpected image size {rgba.shape[:2]}, wanted {(GRID, GRID)}")
    value, confidence = 0, []
    for i in range(4):
        gx, gy = (i % 2) * HAND, (i // 2) * HAND
        mask = rgba[gy:gy + HAND, gx:gx + HAND, 3] > 127
        bits, margins = read_hand(mask, fit_theta(mask))
        value |= bits << (i * 8)
        confidence.extend(margins)
    # Confidence per bit, ordered LSB-first to match the u32's bit numbering.
    conf = [0.0] * 32
    for i in range(4):
        for d in range(8):
            conf[i * 8 + (7 - d)] = confidence[i * 8 + d]
    return value, conf


# ---------------------------------------------------------------- verification

class Renderer:
    """The reference renderer, used to prove a guess byte-for-byte."""

    def __init__(self, workdir):
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "render.cpp")
        if not os.path.exists(src):
            raise SystemExit("solver/render.cpp is missing")
        cxx = next((c for c in ("c++", "g++", "clang++") if shutil.which(c)), None)
        if cxx is None:
            raise SystemExit("need a C++ compiler (c++, g++ or clang++) to verify")
        self.exe = os.path.join(workdir, "render")
        self.workdir = workdir
        subprocess.run([cxx, "-O2", "-o", self.exe, src], check=True)

    def render_many(self, values):
        """Render a batch of u32s to raw RGBA, one process start for the lot."""
        out = os.path.join(self.workdir, "batch.rgba")
        payload = "".join(f"{v:08x}\n" for v in values).encode()
        subprocess.run([self.exe, "--batch", out], input=payload, check=True)
        buf = np.fromfile(out, dtype=np.uint8)
        n = GRID * GRID * 4
        return buf.reshape(len(values), n)


def candidates(value, conf, max_dist):
    """The guess first, then flips ordered by how unsure the reading was."""
    yield value
    order = sorted(range(32), key=lambda b: conf[b])
    for dist in range(1, max_dist + 1):
        for combo in combinations(order, dist):
            v = value
            for b in combo:
                v ^= 1 << b
            yield v


def recover_chunk(png_bytes, renderer, index):
    """Read a chunk and confirm it reproduces the carved image exactly."""
    guess, conf = read_u32(png_bytes)
    target = np.array(Image.open(io.BytesIO(png_bytes)).convert("RGBA"),
                      dtype=np.uint8).ravel()

    batch, tried = [], 0
    for cand in candidates(guess, conf, MAX_HAMMING):
        batch.append(cand)
        if len(batch) < 128:
            continue
        hit = _check_batch(renderer, batch, target)
        tried += len(batch)
        if hit is not None:
            _report(index, guess, hit, tried)
            return hit
        batch = []
    if batch:
        hit = _check_batch(renderer, batch, target)
        tried += len(batch)
        if hit is not None:
            _report(index, guess, hit, tried)
            return hit

    raise SystemExit(f"chunk {index}: no candidate within Hamming distance "
                     f"{MAX_HAMMING} of {guess:08x} reproduces the image")


def _check_batch(renderer, batch, target):
    rendered = renderer.render_many(batch)
    for k in range(len(batch)):
        if np.array_equal(rendered[k], target):
            return batch[k]
    return None


def _report(index, guess, hit, tried):
    if hit == guess:
        print(f"  chunk {index}: 0x{hit:08x}  (read directly, exact pixel match)")
    else:
        d = bin(hit ^ guess).count("1")
        print(f"  chunk {index}: 0x{hit:08x}  (CV read 0x{guess:08x}, corrected "
              f"{d} bit{'s' if d > 1 else ''} after {tried} renders)")


# ---------------------------------------------------------------- main

def main():
    t0 = time.time()
    dist = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "dist")
    binary = os.path.join(dist, "kuji-in")
    if not os.path.exists(binary):
        raise SystemExit(f"no binary at {binary}")

    print(f"[1] carving PNGs out of {binary}")
    pngs = carve_pngs(binary)
    print(f"    found {len(pngs)} embedded PNGs: "
          + ", ".join(str(len(p)) for p in pngs) + " bytes")
    if len(pngs) != 4:
        raise SystemExit(f"expected 4 embedded PNGs, got {len(pngs)}")

    with tempfile.TemporaryDirectory() as work:
        print("[2] building the reference renderer")
        renderer = Renderer(work)

        print("[3] reading the fingers")
        chunks = [recover_chunk(p, renderer, i) for i, p in enumerate(pngs)]

    body = b"".join(struct.pack("<I", c) for c in chunks)
    try:
        flag = (PREFIX + body + b"}").decode("ascii")
    except UnicodeDecodeError:
        raise SystemExit(f"recovered non-ASCII body: {body!r}")

    print(f"[4] candidate flag: {flag}")
    print("[5] asking the binary")
    proc = subprocess.run([binary, flag], capture_output=True, text=True)
    out = proc.stdout.strip()
    print(f"    $ {os.path.relpath(binary)} '{flag}'")
    print(f"    {out}  (exit {proc.returncode})")
    if proc.returncode != 0 or "jutsu complete" not in out:
        raise SystemExit("the binary rejected the recovered flag")

    print(f"\nFLAG: {flag}")
    print(f"solved in {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
