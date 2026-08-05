"""Statistical leak tests (SPEC.md §6).

Run against the frames as decoded back out of the *shipped* dist artifacts, not
against the in-memory generator output, so that packaging bugs are caught too.

Exits nonzero on any failure. If a check here fails the challenge is broken -
fix the generator, do not ship it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pack import (  # noqa: E402
    ZIP_DATE_TIME,
    decode_png_1bit,
    png_chunk_tags,
    read_zip_frames,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORR_MAX = 0.05

# Shortest flag fragment that cannot plausibly be a chance collision.
FLAG_FRAGMENT_MIN = 6
# Short (4-5 char) coincidences tolerated before it stops looking like luck.
MAX_CHANCE_HITS = 2


class Report:
    def __init__(self, tier: str):
        self.tier = tier
        self.rows: list[tuple[int, str, bool, str]] = []

    def add(self, n: int, name: str, ok: bool, detail: str) -> None:
        self.rows.append((n, name, ok, detail))
        print(f"  [{'PASS' if ok else 'FAIL'}] {n:>2}. {name:<26} {detail}")

    @property
    def ok(self) -> bool:
        return all(r[2] for r in self.rows)


def _blur(a: np.ndarray, k: int = 3) -> np.ndarray:
    """Circular box blur over the last two (spatial) axes."""
    out = np.zeros(a.shape, dtype=np.float64)
    r = k // 2
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out += np.roll(a, shift=(dy, dx), axis=(-2, -1))
    return out / (k * k)


def corr(a: np.ndarray, b: np.ndarray) -> float:
    a = a.ravel().astype(np.float64)
    b = b.ravel().astype(np.float64)
    a -= a.mean()
    b -= b.mean()
    d = np.linalg.norm(a) * np.linalg.norm(b)
    return float(a @ b / d) if d > 1e-12 else 0.0


def archive_path(meta: dict, dist_dir: str) -> str:
    return os.path.join(dist_dir, f"{meta['name']}.zip")


def load_dist(meta: dict, dist_dir: str) -> tuple[np.ndarray, list[tuple[str, bytes]]]:
    """Decode the shipped archive back to block-resolution frames."""
    entries = read_zip_frames(archive_path(meta, dist_dir))
    if len(entries) != meta["frames"]:
        raise SystemExit(f"archive holds {len(entries)} frames, expected {meta['frames']}")
    b = meta["block"]
    px = np.stack([decode_png_1bit(data, name) for name, data in entries])
    n, hp, wp = px.shape
    if (hp, wp) != (meta["h_blocks"] * b, meta["w_blocks"] * b):
        raise SystemExit(f"frame size {wp}x{hp} != expected "
                         f"{meta['w_blocks']*b}x{meta['h_blocks']*b}")
    return px.reshape(n, hp // b, b, wp // b, b)[:, :, 0, :, 0], entries


def dist_files(dist_dir: str) -> list[str]:
    """Shipped artifacts in dist/. Dotfiles are repo scaffolding (the template's
    placeholder .gitignore), not artifacts, so they are not compared or scanned."""
    out = []
    for root, _, files in os.walk(dist_dir):
        out += [os.path.join(root, f) for f in sorted(files) if not f.startswith(".")]
    return sorted(out)


def tree_digest(root: str) -> list[tuple[str, str]]:
    return [
        (os.path.relpath(p, root), hashlib.sha256(open(p, "rb").read()).hexdigest())
        for p in dist_files(root)
    ]


def check_tier(tier: str, build_dir: str, dist_dir: str, run_solver: bool, run_determinism: bool) -> Report:
    with open(os.path.join(build_dir, "meta.json")) as fh:
        meta = json.load(fh)
    masks = np.load(os.path.join(build_dir, "masks.npy"))
    frames, entries = load_dist(meta, dist_dir)

    ref = np.load(os.path.join(build_dir, "frames.npy"))
    if frames.shape != ref.shape or not np.array_equal(frames, ref):
        raise SystemExit(f"{tier}: dist artifact does not round-trip to the generated frames")

    n, h, w = frames.shape
    p, chunks = meta["p"], meta["chunks"]
    per = meta["frames_per_chunk"]
    segs = [(i, slice(i * per, min((i + 1) * per, n))) for i in range(chunks)]
    r = Report(tier)

    # 1. mean image is flat: density inside vs outside the mask.
    #
    # The i.i.d. binomial sigma is the wrong null here. Frames are deliberately
    # autocorrelated in time, so a region's density series is an AR(1) process
    # with far fewer effective samples than frames; the naive sigma understates
    # the spread of dd by ~1.8x on the easy tier. Both the strict binomial
    # bound and the effective-sample-size bound are reported, and the check
    # additionally requires that the mean image itself cannot discriminate
    # blocks - which is the property that actually matters.
    worst_d, worst_r = (0.0, 0.0, 0.0, -1), (0.0, -1)
    for i, sl in segs:
        m, f = masks[i], frames[sl]
        nf = f.shape[0]
        s_in, s_out = f[:, m].mean(axis=1), f[:, ~m].mean(axis=1)
        delta = abs(s_in.mean() - s_out.mean())
        sig_iid = np.sqrt(p * (1 - p) * (1 / (m.sum() * nf) + 1 / ((~m).sum() * nf)))
        var = 0.0
        for series, n_blocks in ((s_in, m.sum()), (s_out, (~m).sum())):
            rho = float(np.clip(corr(series[:-1], series[1:]), 0.0, 0.99))
            var += p * (1 - p) / n_blocks / nf * (1 + rho) / (1 - rho)
        sig_eff = np.sqrt(var)
        if delta / sig_eff > (worst_d[0] / worst_d[1] if worst_d[1] else -1):
            worst_d = (delta, sig_eff, sig_iid, i)
        worst_r = max(worst_r, (abs(corr(f.mean(axis=0), m)), i))
    ok = worst_d[0] < 3 * worst_d[1] and worst_r[0] < CORR_MAX
    r.add(1, "mean image flat", ok,
          f"max |dd|={worst_d[0]:.2e} (chunk {worst_d[3]}) vs 3s_eff={3*worst_d[1]:.2e} "
          f"[3s_iid={3*worst_d[2]:.2e}]; r(mean img, mask)={worst_r[0]:.4f} < {CORR_MAX}")

    # 2. per-frame density within p +- 4 sigma, and no drift over time.
    dens = frames.reshape(n, -1).mean(axis=1)
    sigma = np.sqrt(p * (1 - p) / (h * w))
    dev = np.abs(dens - p).max() / sigma
    trend = corr(dens, np.arange(n))
    r.add(2, "per-frame density", dev < 4 and abs(trend) < 0.15,
          f"max dev={dev:.2f}s (<4), trend r={trend:+.4f} (|r|<0.15)")

    # 3. temporal variance map vs mask.
    worst = max((abs(corr(frames[sl].astype(np.float64).var(axis=0), masks[i])), i) for i, sl in segs)
    r.add(3, "temporal variance map", worst[0] < CORR_MAX,
          f"max |r|={worst[0]:.4f} (chunk {worst[1]}) < {CORR_MAX}")

    # 4/5. Undirected temporal statistics must not see the mask.
    #
    # The literal per-block forms (XOR / AND at the same location) are provably
    # blind: any nonzero motion vector makes frame[t+1][x] independent of
    # frame[t][x], so both are p-only constants no matter what the coherence
    # is. They are worth running - they prove the naive attack fails - but on
    # their own they have no teeth, and would pass a generator with separate
    # per-region coherence or an incoherent background.
    #
    # Blurring first is what gives them teeth, and it is what a competitor
    # actually tries. A coherent patch translated by one block still overlaps
    # itself under a 3x3 box, so blur-then-compare recovers the *magnitude* of
    # temporal autocorrelation while staying blind to its direction. On a
    # generator with per-region coherence this lights the flag up at r ~ 0.73;
    # on the shipped hard tier it stays at the noise floor because both regions
    # share one keep array and differ only in direction.
    #
    # The blurred forms are hard-tier only. The easy tier's background is
    # incoherent by design, so its motion is *supposed* to be recoverable -
    # that is the whole tier.
    blurred = tier == "hard"
    bl = {i: _blur(frames[sl].astype(np.float64)) for i, sl in segs} if blurred else {}

    worst = (0.0, -1)
    for i, sl in segs:
        acc = (frames[sl][:-1] ^ frames[sl][1:]).sum(axis=0).astype(np.float64)
        worst = max(worst, (abs(corr(acc, masks[i])), i))
    extra = (0.0, -1)
    for i in bl:
        extra = max(extra, (abs(corr(np.abs(np.diff(bl[i], axis=0)).mean(axis=0), masks[i])), i))
    r.add(4, "naive frame-diff", max(worst[0], extra[0]) < CORR_MAX,
          f"raw |r|={worst[0]:.4f}" + (f", blurred |r|={extra[0]:.4f}" if blurred else "")
          + f" < {CORR_MAX}")

    worst = (0.0, -1)
    for i, sl in segs:
        acc = (frames[sl][:-1] & frames[sl][1:]).sum(axis=0).astype(np.float64)
        worst = max(worst, (abs(corr(acc, masks[i])), i))
    extra = (0.0, -1)
    for i in bl:
        x, y = bl[i][:-1], bl[i][1:]
        lag1 = ((x * y).mean(axis=0) - x.mean(axis=0) * y.mean(axis=0)) / (
            np.sqrt(x.var(axis=0) * y.var(axis=0)) + 1e-12)
        extra = max(extra, (abs(corr(lag1, masks[i])), i))
    r.add(5, "undirected correlation", max(worst[0], extra[0]) < CORR_MAX,
          f"raw |r|={worst[0]:.4f}" + (f", blurred lag-1 |r|={extra[0]:.4f}" if blurred else "")
          + f" < {CORR_MAX}")
    del bl

    # 6. file-size uniformity, measured on the stored entries inside the
    #    archive - the form the competitor actually receives.
    sizes = np.array([len(data) for _, data in entries])
    cv = sizes.std() / sizes.mean()
    r.add(6, "file-size uniformity", cv < 0.01,
          f"CV={cv*100:.3f}% < 1.000% ({sizes[0]}B x {len(sizes)} frames)")

    # 7. metadata: only critical PNG chunks, and an archive that carries no
    #    build fingerprint (real mtimes, comments, or extra fields).
    allowed = {b"IHDR", b"IDAT", b"IEND", b"PLTE"}
    bad = [name for name, data in entries if set(png_chunk_tags(data)) - allowed]
    with zipfile.ZipFile(archive_path(meta, dist_dir)) as zf:
        zbad = [
            i.filename for i in zf.infolist()
            if i.date_time != ZIP_DATE_TIME or i.comment or i.extra
        ]
        zcomment = zf.comment
    ok = not bad and not zbad and not zcomment
    detail = "all frames IHDR/IDAT/IEND; archive: fixed timestamps, no comments/extra fields"
    if bad or zbad or zcomment:
        detail = f"{len(bad)} frame(s) with ancillary chunks, {len(zbad)} entry(s) with metadata"
    r.add(7, "metadata", ok, detail)

    # 8. flag not present in dist bytes, nor any recoverable fragment of it.
    #
    # A 4-byte match inside megabytes of deflate output is not a leak, it is
    # this test's own coincidence rate. With 31 four-character substrings
    # against a near-uniform blob it trips by chance in roughly 1 build in 46
    # (measured: random 4-char strings occur at 6e-4 each in a 3 MB archive).
    # Such a match is unrecoverable - it sits in random bytes and does not
    # locate the rest of the flag.
    #
    # Every real embedding route - a tEXt chunk, an entry name, a stray file,
    # an uncompressed copy - writes the *whole* flag. So requiring 6+
    # characters keeps full sensitivity to actual leaks while dropping the
    # false-positive rate to about 1 build in 3.2 million. Short matches still
    # fail if there are more of them than chance can account for.
    flag = meta["flag"]
    subs = {flag[i:j] for i in range(len(flag)) for j in range(i + 4, len(flag) + 1)}
    files = dist_files(dist_dir)
    total = sum(os.path.getsize(f) for f in files)
    hits = []
    for f in files:
        blob = open(f, "rb").read()
        hits += [(len(s), s, os.path.basename(f)) for s in subs if s.encode() in blob]
    real = sorted((h for h in hits if h[0] >= FLAG_FRAGMENT_MIN), reverse=True)
    chance = [h for h in hits if h[0] < FLAG_FRAGMENT_MIN]
    expected = sum(max(total - len(s) + 1, 0) * 256.0 ** -len(s) for s in subs)
    ok = not real and len(chance) <= MAX_CHANCE_HITS
    detail = (f"{len(subs)} substrings x {len(files)} file(s): {len(real)} fragment(s) "
              f">={FLAG_FRAGMENT_MIN}c, {len(chance)} short "
              f"(expect {expected:.3f} by chance, allow {MAX_CHANCE_HITS})")
    if real:
        detail += f" - LEAKED {real[0][1]!r} in {real[0][2]}"
    elif chance:
        detail += f" - coincidence {chance[0][1]!r}"
    r.add(8, "flag not in bytes", ok, detail)

    # 9. the solver recovers the flag from dist/ alone.
    if run_solver:
        best = _solver_corr(dist_dir, meta, masks, segs)
        r.add(9, "solver works", best > 0.6, f"min per-chunk |r| with mask = {best:.3f} > 0.600")
    else:
        r.add(9, "solver works", True, "skipped (--no-solver)")

    # 10. determinism: rebuild from scratch and compare the dist tree.
    if run_determinism:
        same, detail = _rebuild_identical(tier, meta)
        r.add(10, "determinism", same, detail)
    else:
        r.add(10, "determinism", True, "skipped (--no-determinism)")

    return r


def _solver_corr(dist_dir: str, meta: dict, masks: np.ndarray, segs) -> float:
    """Run the shipped solver against dist/ and correlate its output with the mask."""
    sys.path.insert(0, os.path.join(ROOT, "solver"))
    import solve as solver

    frames, _ = solver.load(os.path.join(dist_dir, f"{meta['name']}.zip"))
    scores = {v: float(solver.box_filter(solver.accumulate(frames, v)).var()) for v in solver.CANDIDATES}
    best_v = max(scores, key=scores.get)
    worst = 1.0
    for i, sl in segs:
        m = solver.box_filter(solver.accumulate(frames[sl], best_v))
        worst = min(worst, abs(corr(m, masks[i])))
    return worst


def _rebuild_identical(tier: str, meta: dict) -> tuple[bool, str]:
    py = sys.executable
    with tempfile.TemporaryDirectory(prefix="rdk-det-") as tmp:
        b2, d2 = os.path.join(tmp, "build"), os.path.join(tmp, "dist")
        cmd = [py, os.path.join(ROOT, "src", "generate.py"), "--tier", tier,
               "--flag", meta["flag"], "--seed", str(meta["seed"]), "--out", b2]
        subprocess.run(cmd, check=True, capture_output=True)
        subprocess.run([py, os.path.join(ROOT, "src", "pack.py"), "--build", b2, "--out", d2],
                       check=True, capture_output=True)
        a = tree_digest(os.path.join(ROOT, "dist"))
        b = tree_digest(d2)
        if a == b:
            return True, f"{len(a)} file(s) byte-identical across two builds"
        diff = [x[0] for x, y in zip(a, b) if x != y] or ["<file list differs>"]
        return False, f"{len(diff)} file(s) differ: {diff[:3]}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="RDK leak tests")
    ap.add_argument("--tiers", nargs="*", default=["easy", "hard"])
    ap.add_argument("--build", default=os.path.join(ROOT, "build"))
    ap.add_argument("--dist", default=os.path.join(ROOT, "dist"))
    ap.add_argument("--no-solver", action="store_true")
    ap.add_argument("--no-determinism", action="store_true")
    a = ap.parse_args(argv)

    names = {"easy": "coherence", "hard": "akinetopsia"}
    reports = []
    for tier in a.tiers:
        build_dir = os.path.join(a.build, tier)
        print(f"\n=== {tier} tier ({names[tier]}) ===")
        reports.append(check_tier(tier, build_dir, a.dist, not a.no_solver, not a.no_determinism))

    failed = [f"{r.tier}#{n} {name}" for r in reports for n, name, ok, _ in r.rows if not ok]
    print()
    if failed:
        print(f"LEAKTEST FAILED: {len(failed)} check(s): {', '.join(failed)}")
        return 1
    print(f"LEAKTEST PASSED: {sum(len(r.rows) for r in reports)} checks across {len(reports)} tier(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
