"""Flag text -> block-resolution binary masks.

The mask lives on the block grid, never on the pixel grid. It must be strictly
binary: any antialiasing that survives into the mask would make the coherence
field position-dependent at the sub-block level, which is a leak.
"""

from __future__ import annotations

import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "font.ttf")

# Characters a chunk may end on. The brace matters: for a flag like
# HIBCHB26{...} the prefix is a natural unit, and without it the splitter
# hacks the first token in half.
SEPARATORS = "_-{"

# Give up on separator-aligned cuts if the best one is this much worse than an
# even split; a wildly lopsided chunk renders at a font size that fails the
# stem-width assert.
MAX_IMBALANCE = 1.5

# Supersampling factor used when rasterising text before the area-downsample.
SUPERSAMPLE = 8

# A stem thinner than this many blocks disappears into the noise floor.
MIN_STEM_BLOCKS = 3


def split_flag(flag: str, chunks: int) -> list[str]:
    """Split ``flag`` into ``chunks`` segments of roughly equal length.

    Prefers to cut immediately after a ``_``/``-`` so a separator ends the
    preceding chunk; that makes reassembly by the solver unambiguous.
    """
    if chunks < 1:
        raise ValueError("chunks must be >= 1")
    if chunks == 1:
        return [flag]
    if chunks > len(flag):
        raise ValueError(f"cannot split {len(flag)}-char flag into {chunks} chunks")

    n = len(flag)
    ideal = n / chunks
    sep_cuts = [i + 1 for i, ch in enumerate(flag) if ch in SEPARATORS and 0 < i + 1 < n]

    cuts = _best_cuts(sep_cuts, n, chunks)
    if cuts is not None:
        widest = max(b - a for a, b in zip([0, *cuts], [*cuts, n]))
        if widest > MAX_IMBALANCE * ideal:
            cuts = None  # separator-aligned split is too lopsided to render
    if cuts is None:
        cuts = [round(n * i / chunks) for i in range(1, chunks)]

    bounds = [0, *cuts, n]
    return [flag[a:b] for a, b in zip(bounds, bounds[1:])]


def _best_cuts(candidates: list[int], n: int, chunks: int) -> list[int] | None:
    """Pick chunks-1 cuts minimising (widest chunk, then imbalance).

    Exhaustive search over separator positions is exponential in the chunk
    count, so this is a DP over (position, chunks placed) carrying the same
    lexicographic cost the caller cares about.
    """
    if len(candidates) < chunks - 1:
        return None
    ideal = n / chunks
    # best[(pos, k)] = (widest, sumsq, cuts) for k chunks closed at pos.
    best: dict[tuple[int, int], tuple[float, float, list[int]]] = {}
    for pos in candidates:
        best[(pos, 1)] = (pos, (pos - ideal) ** 2, [pos])
    for k in range(2, chunks):
        for pos in candidates:
            options = []
            for prev in candidates:
                if prev >= pos or (prev, k - 1) not in best:
                    continue
                widest, sumsq, cuts = best[(prev, k - 1)]
                seg = pos - prev
                options.append((max(widest, seg), sumsq + (seg - ideal) ** 2, [*cuts, pos]))
            if options:
                best[(pos, k)] = min(options, key=lambda o: (o[0], o[1]))
    finals = []
    for pos in candidates:
        if (pos, chunks - 1) in best:
            widest, sumsq, cuts = best[(pos, chunks - 1)]
            seg = n - pos
            finals.append((max(widest, seg), sumsq + (seg - ideal) ** 2, cuts))
    if not finals:
        return None
    return min(finals, key=lambda o: (o[0], o[1]))[2]


def _fit_font(text: str, max_w: int, max_h: int) -> ImageFont.FreeTypeFont:
    """Largest font size whose rendered bbox fits inside (max_w, max_h)."""
    lo, hi = 4, max(8, max_h * 2)
    best = ImageFont.truetype(FONT_PATH, lo)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    while lo <= hi:
        mid = (lo + hi) // 2
        font = ImageFont.truetype(FONT_PATH, mid)
        left, top, right, bottom = probe.textbbox((0, 0), text, font=font)
        if right - left <= max_w and bottom - top <= max_h:
            best, lo = font, mid + 1
        else:
            hi = mid - 1
    return best


def render_chunk(
    text: str,
    w_blocks: int,
    h_blocks: int,
    width_frac: float = 0.85,
    height_frac: float = 0.55,
    supersample: int = SUPERSAMPLE,
) -> np.ndarray:
    """Rasterise ``text`` to a strictly binary (h_blocks, w_blocks) bool array."""
    ss = supersample
    w_px, h_px = w_blocks * ss, h_blocks * ss
    font = _fit_font(text, int(w_px * width_frac), int(h_px * height_frac))

    img = Image.new("L", (w_px, h_px), 0)
    draw = ImageDraw.Draw(img)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    x = (w_px - (right - left)) // 2 - left
    y = (h_px - (bottom - top)) // 2 - top
    draw.text((x, y), text, font=font, fill=255)

    # Hard-threshold at high resolution first so antialiasing never bleeds into
    # the block mask, then downsample by area coverage.
    hard = np.asarray(img, dtype=np.uint8) >= 128
    coverage = hard.reshape(h_blocks, ss, w_blocks, ss).mean(axis=(1, 3))
    return coverage >= 0.5


def _erode(mask: np.ndarray, w: int) -> np.ndarray:
    """Binary erosion by a w x w square (w odd), zero-padded at the border."""
    r = w // 2
    padded = np.pad(mask, r, constant_values=False)
    out = np.ones_like(mask, dtype=bool)
    for dy in range(w):
        for dx in range(w):
            out &= padded[dy : dy + mask.shape[0], dx : dx + mask.shape[1]]
    return out


def _dilate(mask: np.ndarray, w: int) -> np.ndarray:
    r = w // 2
    padded = np.pad(mask, r, constant_values=False)
    out = np.zeros_like(mask, dtype=bool)
    for dy in range(w):
        for dx in range(w):
            out |= padded[dy : dy + mask.shape[0], dx : dx + mask.shape[1]]
    return out


def min_stem_width(mask: np.ndarray, keep_frac: float = 0.90, max_w: int = 11) -> int:
    """Estimate the narrowest stroke width, in blocks.

    Morphological opening by a w x w square deletes any stroke narrower than w.
    The largest w that still preserves ``keep_frac`` of the glyph area is the
    stem width of the thinnest stroke that carries meaningful area.
    """
    area = int(mask.sum())
    if area == 0:
        return 0
    best = 1
    for w in range(3, max_w + 1, 2):
        opened = _dilate(_erode(mask, w), w)
        if opened.sum() >= keep_frac * area:
            best = w
        else:
            break
    return best


def build_masks(
    flag: str,
    chunks: int,
    w_blocks: int,
    h_blocks: int,
    min_stem: int = MIN_STEM_BLOCKS,
    **render_kw,
) -> tuple[list[str], np.ndarray]:
    """Return (chunk_texts, masks) with masks of shape (chunks, h_blocks, w_blocks)."""
    texts = split_flag(flag, chunks)
    masks = np.stack([render_chunk(t, w_blocks, h_blocks, **render_kw) for t in texts])

    for text, m in zip(texts, masks):
        if not m.any():
            raise SystemExit(f"mask for chunk {text!r} is empty")
        stem = min_stem_width(m)
        if stem < min_stem:
            raise SystemExit(
                f"chunk {text!r}: min stem width {stem} blocks < required {min_stem}. "
                f"Use fewer characters per chunk, more chunks, or a wider grid."
            )
    return texts, masks


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="preview flag masks as ASCII")
    ap.add_argument("--flag", required=True)
    ap.add_argument("--chunks", type=int, default=3)
    ap.add_argument("--w-blocks", type=int, default=200)
    ap.add_argument("--h-blocks", type=int, default=112)
    a = ap.parse_args()

    texts, masks = build_masks(a.flag, a.chunks, a.w_blocks, a.h_blocks)
    for text, m in zip(texts, masks):
        print(f"--- {text!r}  stem={min_stem_width(m)} blocks  area={int(m.sum())}")
        rows = m[::4, ::2]
        for row in rows:
            if row.any():
                print("".join("#" if v else "." for v in row))
