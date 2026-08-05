#!/usr/bin/env python3
"""Reference implementation of the zcomposer pipeline. Pure Python, no network.

Mirrors the nested Z7 that src/zcomposer.c sends to Wikimedia's function
orchestrator. The API is authoritative (see PHASE0.md); this file exists to
cross-check it offline and to seed the solver.

Stage map (verified against the live API 2026-07-29):

  Z10366  string to hex (UTF-8)     https://www.wikifunctions.org/wiki/Z10366
  Z10047  to lowercase              https://www.wikifunctions.org/wiki/Z10047
  Z14613  replace character set     https://www.wikifunctions.org/wiki/Z14613
  Z10012  reverse string            https://www.wikifunctions.org/wiki/Z10012
  Z10018  to uppercase              https://www.wikifunctions.org/wiki/Z10018
  Z10944  morse code encode         https://www.wikifunctions.org/wiki/Z10944
  Z10052  remove regular spaces     https://www.wikifunctions.org/wiki/Z10052
  Z10124  SHA-256                   https://www.wikifunctions.org/wiki/Z10124
  Z10000  join two strings          https://www.wikifunctions.org/wiki/Z10000

Note: the spec's Z12812 (Caesar cipher) turned out to be Latin-alphabet-only and
to take no alphabet argument, so the Caesar stage is realised as Z14613 with an
explicit 16 -> 16 mapping. See PHASE0.md P0.2.
"""

import hashlib
import sys
import os

ALPHA = "0123456789abcdef"
SHIFT = 7
# Z14613's "new alphabet" argument: ALPHA rotated left by SHIFT.
ALPHA_SHIFTED = "".join(ALPHA[(i + SHIFT) % len(ALPHA)] for i in range(len(ALPHA)))

MORSE = {'0': '-----', '1': '.----', '2': '..---', '3': '...--', '4': '....-',
         '5': '.....', '6': '-....', '7': '--...', '8': '---..', '9': '----.',
         'a': '.-', 'b': '-...', 'c': '-.-.', 'd': '-..', 'e': '.', 'f': '..-.'}


def caesar(s, k, alpha):
    m = {c: alpha[(alpha.index(c) + k) % len(alpha)] for c in alpha}
    return ''.join(m.get(c, c) for c in s)


def encode(flag):
    h = flag.encode().hex()                       # Z10366 + Z10047
    c = caesar(h, SHIFT, ALPHA)                   # Z14613
    r = c[::-1]                                   # Z10012
    m = ' '.join(MORSE[x] for x in r.lower())     # Z10018 + Z10944
    s = m.replace(' ', '')                        # Z10052
    return s + "|" + hashlib.sha256(flag.encode()).hexdigest()   # Z10000 x2


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    flag = open(os.path.join(here, "flag.txt"), "rb").read().decode().strip()

    if "--verify" in sys.argv:
        out = os.path.join(here, "..", "dist", "out.txt")
        try:
            got = open(out, "rb").read().decode().strip()
        except FileNotFoundError:
            print("ref.py: dist/out.txt missing", file=sys.stderr)
            return 1
        want = encode(flag)
        if got != want:
            print("ref.py: MISMATCH between reference and dist/out.txt", file=sys.stderr)
            print("  want: " + want, file=sys.stderr)
            print("  got : " + got, file=sys.stderr)
            return 1
        print("ref.py: dist/out.txt matches the reference (%d bytes)" % len(got))
        return 0

    print(encode(flag))
    return 0


if __name__ == "__main__":
    sys.exit(main())
