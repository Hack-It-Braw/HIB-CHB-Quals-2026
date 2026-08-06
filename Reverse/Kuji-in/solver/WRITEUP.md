# Kuji-In — writeup

**Flag:** `HIBCHB26{r34d_th3_f1ng3rs}`
**Category:** reverse engineering · **Type:** StaticAttachment · **Value:** 1000

---

## The idea

The challenge is built on [thebabush/llvm-jutsu](https://github.com/thebabush/llvm-jutsu)
(MIT), pinned at commit `04a737b033168125031ef60832de18b20125dd5b` (2025-12-22). It is an
LLVM pass that rewrites every `icmp eq/ne` against an `i32` constant into a call to

```c
int compare_hand_png_i32(uint32_t value, const uint8_t *expectedPng, uint32_t size);
```

At compile time the pass renders the constant as a **256×256 RGBA PNG of four hands** and
embeds those bytes as a private global. At runtime the same renderer runs on the user's
value and the two images are compared — exact `memcmp` first, then a fuzzy pixel-diff path
with a threshold of 100 differing pixels.

The consequence is the whole point of the challenge: **the constant never exists as an
integer anywhere in the binary.** There is nothing to grep for, nothing for a decompiler to
constant-fold, and nothing an LLM can read off a decompilation. The only representation of
the flag is a picture of hands, and the player has to read the fingers.

PNG rendering also uses [lodepng](https://github.com/lvandeve/lodepng) (zlib licence),
vendored inside the upstream repo.

## The encoding

* One `u32` → a 2×2 grid of 128×128 hands.
* Hand `i` sits at column `i % 2`, row `i / 2`, and encodes byte `(value >> (i*8)) & 0xFF`.
  So **top-left is the LSB**, which for a little-endian `memcpy` of ASCII is the *first*
  character of the chunk.
* Within a hand: the thumb is **bit 7**, and the seven fingers left→right are **bits 6..0**.
* **Extended finger = 1, bent finger = 0.** Extended length is `0.25` of the hand box
  (thumb `0.1625`), bent is `0.08` (thumb `0.064`).

Layered on top is anti-LLM noise: each hand is rotated by an arbitrary angle in 0–360°, the
fill hue is shifted, every hand gets its own stroke colour, and each finger is wiggled
slightly in angle and base position. Crucially all of it is derived from a hash of the
**whole `u32`**, not of the individual bytes, so you cannot attack one byte at a time.

## Intended path (by hand)

1. `strings`/`grep` the binary for the flag — nothing. There is no constant to find. The
   only literal is the `HIBCHB26{` prefix.
2. Notice the four `\x89PNG` signatures in `.rodata` and carve them out (see the caveat
   below). Four PNGs, 256×256, ~30 KB each.
3. Open `dist/samples/`. The filenames are the values, so `sample_44434241.png` —
   `"ABCD"` in memory order — hands you the grid order and the bit order in one picture:
   `A B` on the top row, `C D` on the bottom, and the four bytes only differ in the low
   bits, so the low fingers are visibly the ones changing.
4. Rotate each hand until the palm is at the bottom and the fingers point up, then read
   eight bits per hand. 32 hands total.
5. Reassemble the four `u32`s little-endian, wrap in `HIBCHB26{...}`, done.

The per-chunk error message (`hand seal N/4 is malformed`) lets you confirm which carved
PNG maps to which chunk without guessing. It is deliberately not an exploitable oracle: a
chunk is all-or-nothing, so brute-forcing one chunk is ~95⁴ ≈ 8.1e7 executions.

### Carving caveat

A naïve scan for `\x89PNG\r\n\x1a\n` finds **five** hits, not four. lodepng carries its own
copy of the signature for the decoder's header check, and it lands in `.text`. Validate each
hit by requiring a 13-byte `IHDR` as the first chunk, then walk chunks to `IEND` + its CRC.

## Automated path — `solve.py`

Solves from `dist/` alone (the binary and the samples); it never touches `src/`. Needs
`pillow`, `numpy`, `scipy` and a C++ compiler. Runs in ~5 s.

1. **Carve** the four PNGs, IHDR-validated as above.
2. **Split** each into quadrants; quadrant `(i % 2, i // 2)` is byte `i`.
3. **Fit the rotation.** This is the only hard part, because the rotation is arbitrary and
   is *not* recoverable from anything but the picture.
   * Coarse: the palm is the fattest structure in the drawing, so thresholding the distance
     transform (`dist > 7 px`, versus a finger's ~6.7 px outer radius) isolates it. The palm
     always sits at hand-local `(0, 0.20)`, so the direction from the tile centre to that
     blob's centroid gives the angle directly — **no 180° ambiguity to resolve**, unlike a
     PCA-on-the-long-axis approach.
   * That alone is only good to ~15°, because a fan of extended fingers survives the
     threshold too and drags the centroid sideways. At a 15° error the probe points land on
     the wrong fingers.
   * Refine: scan the angle over ±30° in 0.25° steps and score each candidate by
     (a) how much of the palm interior is opaque, plus (b) how much of a thin collar hugging
     the palm's *lower* edge is transparent. Nothing is ever drawn in that collar — fingers
     leave from the top and the thumb's spread stops above `y = 0.29` — so it starts eating
     into the palm the instant the angle is wrong. That asymmetry is what makes the fit
     sharp. The score saturates over a plateau of angles that all fit, so take the plateau's
     **midpoint**; `argmax` sits on whichever edge came first and costs a systematic ~2° bias.

   Measured over 32 known hands this lands the angle to **0.62° worst case, 0.21° mean**.
4. **Read the bits.** Probe the mask along each finger's axis at `0.20` and `0.23` from its
   base (`×0.65` for the thumb), averaged over three lateral offsets. A bent finger's
   capsule plus cap radius (`0.0275`) plus stroke (`0.025`) reaches at most ~`0.142` from its
   base even with the maximum ±`0.02` positional wiggle, while the shortest extended finger
   reaches ~`0.29` — so the probe window sits in a wide, safe gap. With the refined angle
   this reads **256/256 bits correctly** on the known set.
5. **Verify exactly, and self-correct.** `render.cpp` is upstream's rendering math with
   lodepng dropped and the raw RGBA buffer written straight out; re-rendering a candidate
   reproduces the carved image **bit-for-bit**. If the recovered value doesn't match, flip
   bits in increasing Hamming distance up to 2 (1 + 32 + 496 candidates, batched through one
   process start) until it does. Candidates are ordered by the CV's own confidence margin,
   which finds real corrections in a few hundred renders rather than the full 529.

   This is what makes the solver deterministic rather than "usually works": injecting two
   deliberate misreads per chunk, it still recovers every chunk, in 8.3 s total.
6. **Prove it.** Assemble, run `dist/kuji-in "<flag>"`, require exit 0 and the success line.

## The other honest solve path (not patched out)

Every hand's stroke colour and hue shift are pure functions of a `fast_hash` chain over the
**whole** `u32`, and interior fill pixels are written unblended. So a player who measures the
fill hue and the three per-hand stroke colours can brute-force all 2³² candidates with about
three hash rounds each and never render a single image — the colours alone pin the value
down, and the fingers are then just a checksum.

This is left in deliberately. It is a real reverse-engineering insight — noticing that the
"decoration" is keyed on the secret — and rewards exactly the kind of looking-at-the-actual-code
the challenge is trying to encourage. Multiple honest solve paths is a feature.

## Build

```sh
make -C src          # docker build + run, then populates ../dist
./verify.sh          # all 10 gates
python3 solver/solve.py dist
```

Everything happens inside `ubuntu:22.04` with the LLVM 15 apt packages; nothing is installed
on the host. `/usr/lib/llvm-15/bin` goes first on `PATH` so `clang`, `clang++`, `opt`,
`llvm-link` and `llvm-config` all resolve to the same version — version skew between `opt`
and the pass `.so` is the number one way this build fails.

The pass is run on the challenge translation unit **alone**, before `llvm-link` pulls in
lodepng and the helper. It skips functions whose names contain `lodepng` or `compare_hand`,
but lodepng has plenty of internal functions that match neither, so running it on the linked
module would turn the PNG decoder itself into hands.

`src/chall.c` is typed so that exactly four `icmp eq/ne i32 <const>` reach the pass: `memcmp`
results are cast to `long`, the closing brace is checked with `memcmp` rather than a `char`
comparison, helpers return `long`, and the four seals are `#define`d immediates in unrolled
`if`s — never an array, which would be a memory load the pass skips and would leave the
plaintext chunks sitting in `.rodata`.

### Notes from the build

* `-static` linked cleanly, so the artifact has **no shared library dependencies at all**
  (`ldd`: *not a dynamic executable*) and there is no glibc floor to document. 1.25 MB,
  stripped.
* Upstream's Makefile links `-lc++`; the bitcode here is built with `clang++`'s default
  libstdc++, so it links `-lstdc++`. `build.sh` keeps a dynamic
  `-static-libstdc++ -static-libgcc` fallback in case `-static` ever stops working.
* `llvm-config --cxxflags` adds `-fno-exceptions -fno-rtti`; lodepng builds fine that way.
* The `dist/samples/*_white.png` copies are flattened onto white. The raw renders have a
  transparent background, and in a dark-mode image viewer the dark strokes are invisible.

## Verification

`verify.sh` covers all ten gates: the pass log line, no flag text or raw chunk bytes in the
binary, exactly four 256×256 PNGs, the full behaviour matrix (per-chunk errors, garbage,
empty, 200-char, stdin, EOF), size/speed/stripped, a bare-container run, the solver from a
clean sandbox with no `src/`, flag consistency across `challenge.yml` / `src/flag.txt` /
the binary, and no flag chunk value in the sample filenames.

One correction to the build spec: its gate-5 example for a wrong third chunk,
`HIBCHB26{r34d_th3_XXXXXXXX}`, has a **17-character body**, so it trips the length check and
prints `that is not a hand seal.` rather than `hand seal 3/4`. The 16-character form is
`HIBCHB26{r34d_th3XXXXg3rs}`. `verify.sh` checks both.

## Difficulty knobs (not applied)

* **Easier:** rebuild with `-DHAND_ROTATION_MAX=0` for upright hands — which removes the
  entire orientation-fitting problem, i.e. most of the work.
* **Harder:** mix each chunk before the compare (`c ^= 0xA5A5A5A5; c = (c << 7) | (c >> 25);`)
  so the hands no longer spell ASCII and the player loses that sanity check; or
  `-DHAND_ANGLE_AMP=0.09` for noisier fingers.

Any `-DHAND_*` flag **must** be passed to both `llvm-jutsu.so` and `hand_png_helper.bc`, or
the compile-time and runtime images differ and no input is ever accepted.

## Credits

* [thebabush/llvm-jutsu](https://github.com/thebabush/llvm-jutsu) — MIT, the pass and the
  hand renderer. `src/vendor/llvm-jutsu/LICENSE` is kept in place.
* [lodepng](https://github.com/lvandeve/lodepng) by Lode Vandevenne — zlib licence.
