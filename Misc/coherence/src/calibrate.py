"""Coherence sweep for author eyeballing.

Coherence is the one parameter that cannot be picked from theory - it depends
entirely on how it looks in motion. Generate short previews across a range of
c for both tiers and watch them.

Target:
  easy - flag pops within ~1 second, no effort.
  hard - flag is not readable by eye, or is only a maddening flicker.
"""

from __future__ import annotations

import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from generate import TIERS, generate, resolve_params  # noqa: E402
from mask import build_masks  # noqa: E402
from preview import emit, have_ffmpeg  # noqa: E402

SWEEP = [0.15, 0.22, 0.30, 0.40, 0.55, 0.75, 0.90]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="coherence sweep previews")
    ap.add_argument("--flag", default=os.environ.get("CHAL_FLAG"))
    ap.add_argument("--out", default="build/calibrate")
    ap.add_argument("--frames", type=int, default=120, help="frames per sweep point")
    ap.add_argument("--tiers", nargs="*", default=sorted(TIERS))
    ap.add_argument("--c", nargs="*", type=float, default=SWEEP)
    a = ap.parse_args(argv)

    if not have_ffmpeg():
        print("[calibrate] warning: ffmpeg not found, emitting APNG only")

    if not a.flag:
        raise SystemExit("no flag: pass --flag or set $CHAL_FLAG")
    flag = a.flag

    for tier in a.tiers:
        params = resolve_params(tier, {"frames": a.frames})
        params["frames"] -= params["frames"] % params["chunks"]
        _, masks = build_masks(flag, params["chunks"], params["w_blocks"], params["h_blocks"])
        for c in a.c:
            p = dict(params, c=c)
            frames = generate(p, masks)
            stem = os.path.join(a.out, tier, f"c{int(round(c*100)):03d}")
            print(f"[calibrate] {tier} c={c:.2f} -> {stem}.*")
            emit(frames, p["block"], p["fps"], stem)
    print(f"\n[calibrate] watch {a.out}/<tier>/c*.mp4 and pick c per the targets in SPEC.md §5")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
