# Coherence — writeup

**Flag:** `HIBCHB26{r3tin4l_sl1p_1s_th3_k3y}`

## What you are given

`coherence.zip` — 320 PNG frames, 1440×810, 1-bit, intended for 30 fps.

## The intended solve: press play

The frames are a random-dot kinematogram. Every frame on its own is
indistinguishable from uniform noise, and so is the average of all of them —
but a region of the dots moves *coherently* to the right while everything else
is resampled from scratch each frame. Human motion perception segments that
region instantly. Assemble the frames into a video and the flag reads itself
out of the static.

```bash
unzip coherence.zip
ffmpeg -framerate 30 -i coherence/%03d.png -c:v libx264 -crf 0 out.mp4
```

The flag arrives in **four segments** of 80 frames each — roughly 2.7 seconds
apiece — so watch the whole clip rather than a single still.

## Why the obvious static analysis finds nothing

Every frame is an i.i.d. Bernoulli field: each block is set with probability
`p = 0.20`, independently of its neighbours and independently of the flag. The
generator never simulates dot *objects* — an object-based kinematogram moves
position lists around, so coherent dots pile up or thin out inside the flag
region and the mean image shows it as a ghost. This one resamples per block:

```python
sig   = np.roll(G, v_sig)     # a Bernoulli(p) field
fresh = rng.random(shape) < p # also a Bernoulli(p) field
G_next = np.where(keep, np.where(mask, sig, fresh), fresh)
```

Every branch is Bernoulli(p), so `P(G[t][x] = 1) = p` exactly, everywhere,
forever. Averaging all 320 frames buys you a precise measurement of `p` and
nothing else. The flag exists *only* in the correlation between consecutive
frames.

## Solving it without eyes

If you would rather not trust your retina, the same signal is trivially
recoverable. Shift frame `t` by a candidate vector, AND it with frame `t+1`,
accumulate:

```python
acc = sum_t (frame[t+1] & np.roll(frame[t], v))
```

Inside the moving region with the correct `v`, consecutive frames agree
whenever the block was kept (probability `c = 0.90`); elsewhere the background
was resampled and agreement is pure chance:

```
inside mask, correct v : p · (c + (1−c)·p)   = 0.184
elsewhere              : p · p               = 0.040
```

A 4.6× contrast, over 80 frames per segment. Sweep `v` over a small
neighbourhood and `(1,0)` — one block per frame, to the right — dwarfs
everything else.

Note that every dot is a 6×6 pixel block, so downsample to block resolution
first; the block size is recoverable as the largest `B` dividing both
dimensions for which every `B×B` tile is uniform. That gives a 240×135 grid.

Segment the run into its four chunks before accumulating, or the four masks
superimpose into mush.

```bash
python3 solve.py ../dist/coherence.zip
```

Reads the shipped archive directly (or an unpacked directory), works out the
block size and the segment count on its own, and writes one heatmap per chunk
to `out/`.

## The sequel

`akinetopsia` is the same construction with the coherence dropped to 0.30 and
the background moving coherently the *other* way. Your visual system pools the
two opposing signals and reports "static" — playing it back gets you nothing,
and the script above becomes the only way in.
