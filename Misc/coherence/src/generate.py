"""Core random-dot-kinematogram generator.

The flag exists only in the temporal correlation between consecutive frames.

INVARIANT: for every frame t and every block x, P(G[t][x] = 1) = p, independent
of whether x is inside the flag mask.

Every branch of the update rule is an independent Bernoulli(p) field evaluated
at x, so the marginal at every block is exactly p forever, the mean image is
flat, and only *directional* temporal correlation separates mask from
background.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mask import build_masks  # noqa: E402

TIERS = {
    "easy": dict(
        name="coherence",
        w_blocks=240,
        h_blocks=135,
        block=6,          # -> 1440x810; dot size held at 6px, glyphs just get
        p=0.20,           # more blocks to render into
        c=0.90,
        v_sig=(1, 0),
        v_bg=None,  # incoherent background: classic RDK, motion pops out
        frames=320,  # 80 per chunk, as before
        fps=30,
        # Legibility is set by dots per stroke, not by density alone: raising p
        # lifts signal and spurious matches together (contrast is
        # 1 + c(1-p)/p, which *falls* with p). Fewer characters per chunk is
        # the lever that actually works - it widens the stems.
        chunks=4,
        seed=1337,
    ),
    "hard": dict(
        name="akinetopsia",
        w_blocks=240,
        h_blocks=135,
        block=4,
        p=0.10,
        c=0.30,
        v_sig=(1, 0),
        v_bg=(-1, 0),  # background is coherent too, just opposite
        frames=800,  # 200 per chunk, as before
        fps=60,
        chunks=4,
        seed=90210,
    ),
}


def _shifted(g: np.ndarray, v: tuple[int, int]) -> np.ndarray:
    """np.roll by a (vx, vy) block vector. Wraparound is intentional: the field
    is toroidal, so there are no edge artifacts and no border leak."""
    return np.roll(g, shift=(v[1], v[0]), axis=(0, 1))


def generate(params: dict, masks: np.ndarray) -> np.ndarray:
    """Run the RDK update rule. Returns (frames, h_blocks, w_blocks) bool."""
    h, w = params["h_blocks"], params["w_blocks"]
    n, p, c = params["frames"], params["p"], params["c"]
    v_sig, v_bg = tuple(params["v_sig"]), params["v_bg"]
    v_bg = tuple(v_bg) if v_bg is not None else None
    chunks = params["chunks"]
    if masks.shape != (chunks, h, w):
        raise ValueError(f"mask shape {masks.shape} != {(chunks, h, w)}")

    per_chunk = n // chunks
    rng = np.random.default_rng(params["seed"])
    out = np.empty((n, h, w), dtype=bool)

    g = rng.random((h, w)) < p
    out[0] = g
    for t in range(1, n):
        # Mask for the frame being produced. Chunk transitions are just a mask
        # swap; the invariant holds straight through them.
        mask_t = masks[min(t // per_chunk, chunks - 1)]

        sig = _shifted(g, v_sig)
        # ONE keep array, shared by both regions. Separate coherence variables
        # would give the two regions different autocorrelation *magnitudes*,
        # which a plain frame-diff heatmap would reveal. Same c everywhere,
        # only the direction differs.
        fresh = rng.random((h, w)) < p
        keep = rng.random((h, w)) < c
        bg = fresh if v_bg is None else _shifted(g, v_bg)

        g = np.where(keep, np.where(mask_t, sig, bg), fresh)
        out[t] = g
    return out


def resolve_params(tier: str, overrides: dict) -> dict:
    params = dict(TIERS[tier])
    params["tier"] = tier
    for k, v in overrides.items():
        if v is not None:
            params[k] = v
    return params


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="generate RDK frames")
    ap.add_argument("--tier", choices=sorted(TIERS), required=True)
    ap.add_argument("--flag", default=os.environ.get("CHAL_FLAG"),
                    help="flag string; defaults to $CHAL_FLAG. Never hardcoded here.")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--out", required=True, help="output directory for intermediates")
    ap.add_argument("--w-blocks", type=int)
    ap.add_argument("--h-blocks", type=int)
    ap.add_argument("--block", type=int)
    ap.add_argument("-p", "--p", type=float, dest="p")
    ap.add_argument("-c", "--c", type=float, dest="c")
    ap.add_argument("--v-sig", type=str, help="e.g. 1,0")
    ap.add_argument("--v-bg", type=str, help="e.g. -1,0 or 'none'")
    ap.add_argument("--frames", type=int)
    ap.add_argument("--fps", type=int)
    ap.add_argument("--chunks", type=int)
    a = ap.parse_args(argv)
    if not a.flag:
        raise SystemExit("no flag: pass --flag or set $CHAL_FLAG (build.sh reads src/flag.txt)")

    def vec(s):
        if s is None:
            return None
        if s.strip().lower() in ("none", "null", ""):
            return "NONE"
        x, y = (int(v) for v in s.split(","))
        return (x, y)

    overrides = {
        k: getattr(a, k)
        for k in ("seed", "w_blocks", "h_blocks", "block", "p", "c", "frames", "fps", "chunks")
    }
    v_sig, v_bg = vec(a.v_sig), vec(a.v_bg)
    if v_sig is not None:
        overrides["v_sig"] = v_sig
    if v_bg is not None:
        overrides["v_bg"] = None if v_bg == "NONE" else v_bg

    params = resolve_params(a.tier, overrides)
    if params["frames"] % params["chunks"]:
        raise SystemExit("frames must be divisible by chunks")

    texts, masks = build_masks(a.flag, params["chunks"], params["w_blocks"], params["h_blocks"])
    frames = generate(params, masks)

    os.makedirs(a.out, exist_ok=True)
    np.save(os.path.join(a.out, "frames.npy"), frames)
    np.save(os.path.join(a.out, "masks.npy"), masks)
    meta = dict(params)
    meta["flag"] = a.flag
    meta["chunk_texts"] = texts
    meta["frames_per_chunk"] = params["frames"] // params["chunks"]
    with open(os.path.join(a.out, "meta.json"), "w") as fh:
        json.dump(meta, fh, indent=2, sort_keys=True)

    dens = frames.mean()
    print(
        f"[generate] tier={a.tier} grid={params['w_blocks']}x{params['h_blocks']} "
        f"block={params['block']} frames={params['frames']} p={params['p']} c={params['c']} "
        f"v_sig={params['v_sig']} v_bg={params['v_bg']}"
    )
    print(f"[generate] chunks: {texts}")
    print(f"[generate] measured density {dens:.5f} (target {params['p']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
