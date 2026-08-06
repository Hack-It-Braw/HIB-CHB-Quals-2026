# Akinetopsia — writeup

**Flag:** `HIBCHB26{r3tin4l_sl1p_1s_th3_k3y}`

Akinetopsia is motion blindness: the visual world arrives as a sequence of
frozen stills, each one perfectly sharp and perfectly useless. This challenge
inverts the condition. The frames are the useless part. Everything is in the
motion.

## What you are given

`akinetopsia.zip` — 800 PNG frames, 960×540, 1-bit, 60 fps. Unzip and you have
a frame sequence; there is no format puzzle here and none is intended.

This is the same construction as its easier sibling `coherence`, with the
coherence dropped from 0.90 to 0.30 and — the part that matters — a background
that moves coherently in the opposite direction instead of being resampled.

## Before you start: work at block resolution

Every dot is a 4×4 square of pixels, not a single pixel. The whole construction
lives on that block grid, and motion vectors are in block units.

Downsample before doing anything else. You can recover the block size from the
data alone: it is the largest `B` dividing both dimensions for which every
`B×B` tile is uniform. Working at pixel resolution instead costs you 16× the
memory and buys nothing — every pixel in a block is a copy of its neighbours.

That leaves a `240 × 135` block grid.

## Everything that does not work

**A single frame.** Each frame is an i.i.d. Bernoulli field: every block is 1
with probability `p`, independently of every other block and independently of
the flag. There is no spatial structure at all. Autocorrelation, FFT, entropy
maps, thresholding — nothing, because there is nothing there.

**The average of all frames.** The obvious next move, and the one the
construction is specifically built to defeat. The generator never simulates dot
*objects*; an object-based RDK moves position lists around, so coherent dots
pile up or thin out inside the flag region and the mean image shows the flag as
a ghost. This one resamples per block instead:

```python
sig   = np.roll(G, v_sig)     # a Bernoulli(p) field
bg    = np.roll(G, v_bg)      # also a Bernoulli(p) field
fresh = rng.random(shape) < p # also a Bernoulli(p) field
G_next = np.where(keep, np.where(mask, sig, bg), fresh)
```

Every branch is Bernoulli(p), so `P(G[t][x] = 1) = p` exactly, everywhere,
forever. The mean image is flat to within counting noise. Averaging 800 frames
buys you a very precise measurement of `p` and nothing else.

**Per-block temporal variance.** The marginal is identical inside and outside
the mask, so the variance is `p(1−p)` on both sides.

**Undirected temporal correlation** — `frame[t] AND frame[t+1]`, or
`frame[t] XOR frame[t+1]`, accumulated. This is the one that feels like it
should work, and here it is exactly as flat as the mean image. Both
regions carry the *same* coherence `c` — the generator draws a single `keep`
array shared by mask and background, so the *magnitude* of temporal
autocorrelation is identical everywhere. Only the direction differs. Compare
`frame[t+1][x]` against `frame[t][x]` and you are comparing two independent
values whether or not `x` is on a glyph:

```
E[frame[t] AND frame[t+1]] = p²      everywhere
E[frame[t] XOR frame[t+1]] = 2p(1−p) everywhere
```

Undirected statistics are blind here by construction. You need the direction.

**Playing it back.** On `coherence` this *is* the solve — 0.90 coherence
against an incoherent background, and the flag jumps out of the noise the
instant it starts moving. Here, at 0.30 with the background moving coherently
the *other* way, your visual system pools both signals and reports "static."
That is the joke in the name.

## The solve

Shift, AND, accumulate:

```python
acc = sum_t (frame[t+1] & np.roll(frame[t], v))
```

For a block inside the mask with the correct `v`, `frame[t+1][x]` equals
`frame[t][x−v]` whenever the block was kept (probability `c`) and is a fresh
draw otherwise:

```
inside mask, correct v : p · (c + (1−c)·p)
elsewhere              : p · p
contrast ratio         : 1 + c(1−p)/p
```

At `p = 0.10, c = 0.30` that is **3.7×**. Per block per frame pair the signal is
buried, but it accumulates linearly while the noise grows as `√n`, so a few
hundred frames is plenty. A 3×3 box filter over the accumulated map (the glyph
stems are ≥3 blocks wide, so this costs no legibility) lifts it the rest of the
way.

You do not need to guess `v`. Sweep a small neighbourhood —
`(±1,0), (0,±1), (±1,±1), (±2,0), (0,±2)` — and take the map with the highest
spatial variance. Only the true motion vectors produce any structure at all:

```
v=  (-1, 0)  var=0.31493   <-- best
v=   (1, 0)  var=0.27322
v=  (0, -1)  var=0.01888
v=   (0, 1)  var=0.01881
        ...                    (everything else, flat)
```

Two vectors light up, not one, and they are negatives of each other: `(1,0)` is
the flag moving right, `(−1,0)` is the background moving left. Either recovers
the flag — one as bright text on dark, one as dark text on bright.

## The last trap

A 33-character flag across 240 blocks is ~7 blocks per glyph, which is
unreadable at 10% density. So the flag is **chunked in time**: four segments,
200 frames each, and the mask swaps between them. Accumulate over all 800 frames
and the four chunks superimpose into mush that looks like a failed solve.

Segment first, then accumulate. If you do not want to guess the chunk count,
build a map from each short window of frames and correlate consecutive windows:
windows inside one chunk share a mask and correlate, windows straddling a
boundary do not. The dips in that profile are the chunk boundaries. Judge those
dips against the profile's own spread, not a fixed fraction of its peak — the
absolute linkage level swings with coherence (~0.20 here, ~0.68 on
`coherence`).

```
$ python3 solve.py akinetopsia.zip
[load] zip 240x135 blocks, 800 frames, block=4px, density=0.0999
[sweep] best vector (-1, 0)
[chunks] detected 4 segment(s)
[chunk 0] frames 0..199   -> out/chunk0.png
[chunk 1] frames 200..399 -> out/chunk1.png
[chunk 2] frames 400..599 -> out/chunk2.png
[chunk 3] frames 600..799 -> out/chunk3.png
```

Stack the four heatmaps and read it off.

## Running the solver

```bash
python3 solve.py ../dist/akinetopsia.zip   # straight off the shipped archive
python3 solve.py ./unpacked/               # or an extracted directory
```

It reads the shipped `.zip` directly or an unpacked directory, and works out the
block size from the tiling. It needs only numpy and pillow, and only the shipped
artifact — no access to the generator, the mask, or the flag.
