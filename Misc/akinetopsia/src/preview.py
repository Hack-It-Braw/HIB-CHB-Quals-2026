"""Author-only preview encoding. Never shipped.

Turns a stack of block-resolution frames into a lossless mp4 (if ffmpeg is
present) and an APNG (always). Lossy encoding is forbidden anywhere near the
real artifacts - it smears coherent regions into visibility - but a preview
that the author watches once is exactly what these are for, so we still use
-crf 0.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pack import upscale, write_png_1bit  # noqa: E402


def have_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def write_frames(frames: np.ndarray, block: int, outdir: str) -> str:
    os.makedirs(outdir, exist_ok=True)
    for i, f in enumerate(frames):
        write_png_1bit(os.path.join(outdir, f"{i:03d}.png"), upscale(f, block))
    return outdir


def encode_mp4(framedir: str, fps: int, out: str) -> tuple[bool, str]:
    """Returns (ok, reason). A missing ffmpeg is a soft degrade; an ffmpeg that
    runs and fails is a real error and must not be reported as 'not found'."""
    if not have_ffmpeg():
        return False, "ffmpeg not found"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-framerate", str(fps), "-i", os.path.join(framedir, "%03d.png"),
        "-c:v", "libx264", "-crf", "0", "-pix_fmt", "yuv420p", out,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode == 0:
        return True, ""
    return False, f"ffmpeg exited {proc.returncode}: {proc.stderr.strip().splitlines()[-1:] or ''}"


def encode_apng(frames: np.ndarray, block: int, fps: int, out: str, max_frames: int = 120) -> None:
    sel = frames[:max_frames]
    imgs = [Image.fromarray((upscale(f, block) * 255).astype(np.uint8), mode="L").convert("P")
            for f in sel]
    imgs[0].save(out, save_all=True, append_images=imgs[1:],
                 duration=max(1, round(1000 / fps)), loop=0, optimize=False)


def emit(frames: np.ndarray, block: int, fps: int, stem: str, keep_frames: bool = False) -> None:
    """Write ``stem``.mp4 (best effort) and ``stem``.png (APNG)."""
    os.makedirs(os.path.dirname(stem) or ".", exist_ok=True)
    tmp = stem + "_frames" if keep_frames else tempfile.mkdtemp(prefix="rdkprev")
    try:
        write_frames(frames, block, tmp)
        ok, reason = encode_mp4(tmp, fps, stem + ".mp4")
        if ok:
            print(f"[preview] {stem}.mp4")
        elif reason == "ffmpeg not found":
            print(f"[preview] warning: ffmpeg not found - skipping {stem}.mp4, APNG only")
        else:
            raise SystemExit(f"[preview] {stem}.mp4 failed: {reason}")
    finally:
        if not keep_frames:
            shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.dirname(stem) or ".", exist_ok=True)
    encode_apng(frames, block, fps, stem + ".png")
    print(f"[preview] {stem}.png (APNG)")


def main(argv=None) -> int:
    import argparse
    import json

    ap = argparse.ArgumentParser(description="encode author previews of a built tier")
    ap.add_argument("--build", required=True)
    ap.add_argument("--out", required=True, help="output stem, e.g. build/preview/hard")
    ap.add_argument("--frames", type=int, default=0, help="truncate (0 = all)")
    a = ap.parse_args(argv)

    frames = np.load(os.path.join(a.build, "frames.npy"))
    with open(os.path.join(a.build, "meta.json")) as fh:
        meta = json.load(fh)
    if a.frames:
        frames = frames[: a.frames]
    emit(frames, meta["block"], meta["fps"], a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
