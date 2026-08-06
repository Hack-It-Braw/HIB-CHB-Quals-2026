#!/usr/bin/env python3
"""zcomposer solver -- offline. Reads dist/out.txt, prints the flag.

=============================================================================
THE COMPOSITION
=============================================================================
The binary sends one nested Z7 (function call) to Wikimedia's function
orchestrator at https://www.wikifunctions.org/w/api.php. Every ZID below is a
real, publicly documented function on Wikifunctions -- nothing is computed
locally. Read them inside-out; that is the pipeline:

  1. Z10366  string to hex (UTF-8)     https://www.wikifunctions.org/wiki/Z10366
  2. Z10047  to lowercase              https://www.wikifunctions.org/wiki/Z10047
  3. Z14613  replace character set     https://www.wikifunctions.org/wiki/Z14613
             old "0123456789abcdef" -> new "789abcdef0123456",
             i.e. a Caesar shift of 7 over the 16-symbol hex alphabet
  4. Z10012  reverse string            https://www.wikifunctions.org/wiki/Z10012
  5. Z10018  to uppercase              https://www.wikifunctions.org/wiki/Z10018
  6. Z10944  morse code encode         https://www.wikifunctions.org/wiki/Z10944
  7. Z10052  remove regular spaces     https://www.wikifunctions.org/wiki/Z10052
  8. Z10124  SHA-256                   https://www.wikifunctions.org/wiki/Z10124
  9. Z10000  join two strings          https://www.wikifunctions.org/wiki/Z10000
             used twice, to glue  stream + "|" + digest

=============================================================================
WHY THIS IS NOT JUST "RUN IT BACKWARDS"
=============================================================================
Stage 7 is lossy. Morse is a variable-length code (1-5 symbols per hex digit)
and it is not prefix-free, so once the inter-letter spaces are gone the 235
symbols of `stream` can be re-segmented into 72 hex tokens 252,532,734,718
different ways. Decompiling the binary tells you all of this and helps you
none: the ambiguity is in the data, not the code.

The way through is to fold the "every decoded byte must be a plausible flag
character" constraint into the segmentation itself, as a DP over
(pos, tokens_used, pending_nibble) -- and crucially to enumerate only through
states from which acceptance is still reachable. A charset-pruned DFS *without*
that reachability guard explores the full 250-billion-node tree and does not
terminate. Run with --measure to see all of this re-derived from the shipped
file.

Two things make it tractable:

  * Stage 4 reversed the hex, so parsing `stream` RIGHT-TO-LEFT yields the
    original hex nibbles in FORWARD order. That is what makes the charset check
    incremental -- a byte can be rejected the moment its two nibbles are known,
    instead of after a full 235-symbol segmentation.

  * You do not need to guess the flag length. 72 tokens (36 bytes) is the
    *shortest* segmentation that survives the charset prune at all, so sweeping
    the token count upwards finds it first, with only 280 survivors. The
    appended SHA-256 then picks the one.
"""

import hashlib
import os
import sys
from functools import lru_cache

ALPHA = "0123456789abcdef"
SHIFT = 7
MORSE = {'0': '-----', '1': '.----', '2': '..---', '3': '...--', '4': '....-',
         '5': '.....', '6': '-....', '7': '--...', '8': '---..', '9': '----.',
         'a': '.-', 'b': '-...', 'c': '-.-.', 'd': '-..', 'e': '.', 'f': '..-.'}

# a morse token decodes to a ciphered hex digit; un-Caesar it back to plaintext
UNSHIFT = {c: ALPHA[(ALPHA.index(c) - SHIFT) % 16] for c in ALPHA}
CODES = tuple(sorted(((code, UNSHIFT[ch]) for ch, code in MORSE.items()),
                     key=lambda t: -len(t[0])))

FLAGCHARS = ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
             "0123456789_{}")
GOODBYTE = frozenset(ord(c) for c in FLAGCHARS)

MAX_TOKENS = 100          # ~50-byte flags; well past anything plausible


def load(path):
    raw = open(path, "rb").read().decode().strip()
    if "|" not in raw:
        raise SystemExit("solve.py: %s has no '|' separator" % path)
    stream, digest = raw.rsplit("|", 1)
    return stream, digest


# ---------------------------------------------------------------------------
# The DP.
#
# State is (pos, tokens_left, pending), consuming `stream` from the RIGHT end:
#   pos          how much of the stream is still unconsumed (we eat suffixes)
#   tokens_left  how many morse tokens the remainder must still be cut into
#   pending      the high nibble of a byte whose low nibble is not yet read
#
# ways() counts completions. It doubles as the reachability guard for
# enumerate(): a subtree with ways()==0 is dead and must not be entered.
# ---------------------------------------------------------------------------
def build(stream):

    @lru_cache(maxsize=None)
    def ways(pos, tokens_left, pending):
        if pos == 0:
            return 1 if (tokens_left == 0 and pending is None) else 0
        if tokens_left == 0:
            return 0
        total = 0
        for code, plain in CODES:
            n = len(code)
            if n > pos or stream[pos - n:pos] != code:
                continue
            if pending is None:
                total += ways(pos - n, tokens_left - 1, plain)
            elif int(pending + plain, 16) in GOODBYTE:
                total += ways(pos - n, tokens_left - 1, None)
        return total

    return ways


def enumerate_flags(stream, ways, tokens):
    """Every byte string of `tokens`/2 bytes whose segmentation survives."""
    out = []

    def walk(pos, left, pending, acc):
        if pos == 0:
            out.append(bytes(acc))
            return
        for code, plain in CODES:
            n = len(code)
            if n > pos or stream[pos - n:pos] != code:
                continue
            if pending is None:
                if ways(pos - n, left - 1, plain):        # reachability guard
                    walk(pos - n, left - 1, plain, acc)
            else:
                byte = int(pending + plain, 16)
                if byte in GOODBYTE and ways(pos - n, left - 1, None):
                    acc.append(byte)
                    walk(pos - n, left - 1, None, acc)
                    acc.pop()

    walk(len(stream), tokens, None, [])
    return out


def solve(stream, digest, report=None):
    """Sweep token counts upwards; return (flag, tokens, n_candidates)."""
    ways = build(stream)
    n = len(stream)
    for tokens in range(2, MAX_TOKENS + 1, 2):
        if not ways(n, tokens, None):
            continue
        cands = enumerate_flags(stream, ways, tokens)
        if report:
            report(tokens, len(cands))
        for c in cands:
            if hashlib.sha256(c).hexdigest() == digest:
                return c, tokens, len(cands)
    return None, None, 0


# ---------------------------------------------------------------------------
# --measure: re-derive the search-space table in the build spec's section 6
# ---------------------------------------------------------------------------
def measure(stream, digest):
    import time

    n = len(stream)
    sys.setrecursionlimit(20000)

    # Row 1: segmentations into exactly 72 hex morse tokens, no other constraint
    t0 = time.time()
    dp = [[0] * 73 for _ in range(n + 1)]
    dp[0][0] = 1
    for pos in range(1, n + 1):
        cur = dp[pos]
        for code, _plain in CODES:
            k = len(code)
            if k > pos or stream[pos - k:pos] != code:
                continue
            prev = dp[pos - k]
            for t in range(72):
                if prev[t]:
                    cur[t + 1] += prev[t]
    raw = dp[n][72]
    t_raw = time.time() - t0

    # Row 2: same, plus the charset prune, as a memoised DP
    t0 = time.time()
    ways = build(stream)
    cands = enumerate_flags(stream, ways, 72)
    t_dp = time.time() - t0

    # Row 3: plus the SHA-256 filter
    t0 = time.time()
    hits = [c for c in cands if hashlib.sha256(c).hexdigest() == digest]
    t_sha = time.time() - t0

    # Row 4: charset-pruned DFS with NO reachability guard. Budget the node
    # count so this returns; blowing the budget is the point.
    budget = 20_000_000
    state = {"nodes": 0, "found": 0}

    def dfs(pos, left, pending):
        state["nodes"] += 1
        if state["nodes"] > budget:
            raise TimeoutError
        if pos == 0:
            if left == 0 and pending is None:
                state["found"] += 1
            return
        if left == 0:
            return
        for code, plain in CODES:
            k = len(code)
            if k > pos or stream[pos - k:pos] != code:
                continue
            if pending is None:
                dfs(pos - k, left - 1, plain)
            elif int(pending + plain, 16) in GOODBYTE:
                dfs(pos - k, left - 1, None)

    t0 = time.time()
    try:
        dfs(n, 72, None)
        unguarded = "%d (completed)" % state["found"]
    except TimeoutError:
        unguarded = "aborted at %d nodes, %d found" % (budget, state["found"])
    t_dfs = time.time() - t0

    print("stream: %d symbols   digest: %d hex chars" % (n, len(digest)))
    print()
    print("| Approach                                              |   Candidates | Time |")
    print("|-------------------------------------------------------|-------------:|------|")
    print("| Segment into 72 hex morse tokens, no other constraint  | %12d | %.0f ms |" % (raw, t_raw * 1000))
    print("| Same + decoded bytes in [A-Za-z0-9_{}], memoised DP    | %12d | %.0f ms |" % (len(cands), t_dp * 1000))
    print("| Same + SHA-256 filter                                  | %12d | %.0f ms |" % (len(hits), t_sha * 1000))
    print("| Charset-pruned DFS *without* a reachability guard      | %12s | %.0f ms |" % ("--", t_dfs * 1000))
    print()
    print("  unguarded DFS: %s" % unguarded)
    print()

    # Shortest feasible segmentation -- why the solver need not guess a length.
    print("charset-surviving segmentations by token count:")
    for t in range(2, 82, 2):
        c = ways(n, t, None)
        if c:
            print("  %3d tokens (%2d-byte flag): %d" % (t, t // 2, c))
    return 0 if len(hits) == 1 else 1


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    here = os.path.dirname(os.path.abspath(__file__))
    path = args[0] if args else os.path.join(here, "..", "dist", "out.txt")

    sys.setrecursionlimit(20000)
    stream, digest = load(path)

    if "--measure" in sys.argv:
        return measure(stream, digest)

    verbose = "--verbose" in sys.argv
    rep = (lambda t, c: print("  %d tokens -> %d candidates" % (t, c),
                              file=sys.stderr)) if verbose else None

    flag, tokens, ncands = solve(stream, digest, report=rep)
    if flag is None:
        print("solve.py: no candidate matches the SHA-256 verifier", file=sys.stderr)
        return 1

    if verbose:
        print("  matched at %d tokens, %d candidates" % (tokens, ncands),
              file=sys.stderr)
    print(flag.decode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
