#!/usr/bin/env bash
# Verification gates for the "Kuji-In" challenge. Run from the challenge directory.
# Every gate is checked; the script reports each one and exits non-zero if any failed.
set -uo pipefail
cd "$(dirname "$0")"

PASS=0
FAIL=0
ok()   { printf '  \033[32mPASS\033[0m %s\n' "$1"; PASS=$((PASS+1)); }
bad()  { printf '  \033[31mFAIL\033[0m %s\n' "$1"; FAIL=$((FAIL+1)); }
gate() { printf '\n\033[1m%s\033[0m\n' "$1"; }

BIN=dist/kuji-in
FLAG=$(tr -d '\n' < src/flag.txt)
BODY=${FLAG#HIBCHB26\{}; BODY=${BODY%\}}

# --------------------------------------------------------------------------- 1
gate "1. the pass transformed exactly 4 comparisons"
if [ -f build/jutsu.log ]; then
    if grep -q 'Found 4 i32 comparisons' build/jutsu.log; then
        ok "build/jutsu.log: $(tr -d '\n' < build/jutsu.log)"
    else
        bad "build/jutsu.log does not say 'Found 4 i32 comparisons'"
    fi
else
    bad "build/jutsu.log missing (run: make -C src build)"
fi

# --------------------------------------------------------------------------- 2
gate "2. no flag text in the binary"
HITS=$(strings "$BIN" | grep -F 'HIBCHB26' || true)
if [ "$HITS" = "HIBCHB26{" ]; then
    ok "only the wrapper prefix 'HIBCHB26{' appears"
else
    bad "unexpected HIBCHB26 strings: $HITS"
fi
if grep -qF "$BODY" "$BIN"; then
    bad "flag body '$BODY' found in the binary"
else
    ok "flag body '$BODY' does not appear"
fi

# --------------------------------------------------------------------------- 3
gate "3. no chunk constant present as raw little-endian bytes"
python3 - "$BIN" "$BODY" <<'PY'
import sys, struct
data = open(sys.argv[1], 'rb').read()
body = sys.argv[2].encode()
bad = 0
for i in range(0, len(body), 4):
    chunk = body[i:i+4]
    n = data.count(chunk)
    val = struct.unpack('<I', chunk)[0]
    esc = ''.join(f'\\x{b:02x}' for b in chunk)
    if n:
        print(f"  \033[31mFAIL\033[0m chunk {i//4} 0x{val:08X} ({esc}) appears {n}x")
        bad = 1
    else:
        print(f"  \033[32mPASS\033[0m chunk {i//4} 0x{val:08X} ({esc}) absent")
sys.exit(bad)
PY
if [ $? -eq 0 ]; then PASS=$((PASS+4)); else FAIL=$((FAIL+1)); fi

# --------------------------------------------------------------------------- 4
gate "4. exactly 4 PNGs carve out, each 256x256"
if python3 - "$BIN" <<'PY'
import sys, struct, io
from PIL import Image
data = open(sys.argv[1], 'rb').read()
SIG = b'\x89PNG\r\n\x1a\n'
out, i = [], 0
while True:
    i = data.find(SIG, i)
    if i < 0: break
    if data[i+12:i+16] != b'IHDR' or struct.unpack('>I', data[i+8:i+12])[0] != 13:
        i += 1; continue
    p = i + 8
    while p + 8 <= len(data):
        ln = struct.unpack('>I', data[p:p+4])[0]; t = data[p+4:p+8]
        p += 8 + ln + 4
        if t == b'IEND': break
    out.append(data[i:p]); i = p
if len(out) != 4:
    print(f"    carved {len(out)} PNGs, wanted 4"); sys.exit(1)
sizes = []
for k, b in enumerate(out):
    im = Image.open(io.BytesIO(b))
    if im.size != (256, 256):
        print(f"    png {k} is {im.size}, wanted (256, 256)"); sys.exit(1)
    sizes.append(f"{len(b)}B/{im.mode}")
print("    " + ", ".join(sizes))
PY
then ok "4 PNGs, all 256x256"; else bad "PNG carve check"; fi

# --------------------------------------------------------------------------- 5
gate "5. behaviour"
run() {  # run <desc> <expected exit> <expected substring> [args...]
    local desc=$1 want=$2 sub=$3; shift 3
    local out rc
    out=$("$BIN" "$@" 2>&1); rc=$?
    if [ "$rc" -eq "$want" ] && [[ $out == *"$sub"* ]]; then
        ok "$desc -> exit $rc, '$out'"
    else
        bad "$desc -> exit $rc (wanted $want), '$out' (wanted substring '$sub')"
    fi
}
run "correct flag"            0 "jutsu complete"            "$FLAG"
run "wrong chunk 1"           1 "hand seal 1/4"             "HIBCHB26{XXXXXXXXXXXXXXXX}"
run "wrong chunk 2"           1 "hand seal 2/4"             "HIBCHB26{r34dXXXX_f1ng3rs}"
# NB: the build spec writes this case as HIBCHB26{r34d_th3_XXXXXXXX}, whose body is 17
# characters -- it trips the length check instead, so the 16-char form is used here.
run "wrong chunk 3"           1 "hand seal 3/4"             "HIBCHB26{r34d_th3XXXXg3rs}"
run "wrong chunk 4"           1 "hand seal 4/4"             "HIBCHB26{r34d_th3_f1nXXXX}"
run "bad length (spec case)"  1 "not a hand seal"           "HIBCHB26{r34d_th3_XXXXXXXX}"
run "garbage"                 1 "not a hand seal"           "hello world"
run "empty"                   1 "not a hand seal"           ""
run "200 chars"               1 "not a hand seal"           "$(python3 -c 'print("A"*200)')"
run "wrong prefix"            1 "not a hand seal"           "AAAAAAAAA{r34d_th3_f1ng3rs}"
run "missing brace"           1 "not a hand seal"           "HIBCHB26{r34d_th3_f1ng3rsX"

stdin_case() {  # stdin_case <desc> <input> <expected exit> <expected substring>
    local desc=$1 in=$2 want=$3 sub=$4 out rc
    out=$(printf '%s\n' "$in" | "$BIN" 2>&1); rc=$?
    if [ "$rc" -eq "$want" ] && [[ $out == *"$sub"* ]]; then
        ok "stdin: $desc -> exit $rc"
    else
        bad "stdin: $desc -> exit $rc (wanted $want), '$out'"
    fi
}
stdin_case "correct flag" "$FLAG" 0 "jutsu complete"
stdin_case "garbage"      "zzzz"  1 "not a hand seal"
stdin_case "200 chars"    "$(python3 -c 'print("A"*200)')" 1 "not a hand seal"
if out=$("$BIN" < /dev/null 2>&1); rc=$?; [ $rc -eq 1 ]; then
    ok "stdin: EOF -> exit 1, no crash"
else
    bad "stdin: EOF -> exit $rc"
fi

# --------------------------------------------------------------------------- 6
gate "6. size, speed, stripped"
SZ=$(stat -c%s "$BIN")
if [ "$SZ" -lt 3145728 ]; then ok "binary is $SZ bytes (< 3 MB)"
else bad "binary is $SZ bytes (>= 3 MB)"; fi

START=$(date +%s%N)
"$BIN" "$FLAG" > /dev/null
MS=$(( ($(date +%s%N) - START) / 1000000 ))
if [ "$MS" -lt 1000 ]; then ok "accepting run took ${MS}ms (< 1s)"
else bad "accepting run took ${MS}ms"; fi

if file "$BIN" | grep -q 'stripped'; then ok "file: $(file -b "$BIN")"
else bad "not stripped: $(file -b "$BIN")"; fi

# --------------------------------------------------------------------------- 7
gate "7. runs with nothing installed"
# The binary is statically linked, so "runs in a bare ubuntu:22.04" reduces to "has no
# shared library dependencies at all". That is checked directly, then confirmed by
# actually executing it somewhere empty: a real container if docker is up, otherwise a
# chroot containing literally nothing but the binary, which is a strictly harder test.
# ldd exits 1 on a static binary, so capture first rather than piping (pipefail is on).
LDD=$(ldd "$BIN" 2>&1 || true)
INTERP=$(readelf -l "$BIN" 2>/dev/null | grep -i interp || true)
if [[ $LDD == *"not a dynamic executable"* ]] && [ -z "$INTERP" ]; then
    ok "no shared library dependencies, no INTERP segment"
else
    bad "binary has dynamic dependencies: $(echo "$LDD" | tr '\n' ' ')"
fi

RAN=""
if command -v docker > /dev/null 2>&1 && timeout 30 docker info > /dev/null 2>&1; then
    OUT=$(timeout 180 docker run --rm -v "$PWD/dist":/d:ro ubuntu:22.04 /d/kuji-in "$FLAG" 2>&1)
    if [ $? -eq 0 ] && [[ $OUT == *"jutsu complete"* ]]; then
        RAN="bare ubuntu:22.04 container"
    fi
fi
# Fallback: a chroot holding nothing but the binary -- no libc, no /lib, no /proc.
# Harder than a bare ubuntu:22.04 container, but it needs root.
if [ -z "$RAN" ]; then
    SUDO=""
    [ "$(id -u)" -eq 0 ] || { sudo -n true 2>/dev/null && SUDO="sudo -n"; }
    if [ "$(id -u)" -eq 0 ] || [ -n "$SUDO" ]; then
        EMPTY=$(mktemp -d); cp "$BIN" "$EMPTY/kuji-in"
        OUT=$($SUDO chroot "$EMPTY" /kuji-in "$FLAG" 2>&1)
        [ $? -eq 0 ] && [[ $OUT == *"jutsu complete"* ]] && RAN="empty chroot (one file, no libc)"
        $SUDO rm -rf "$EMPTY" 2>/dev/null || rm -rf "$EMPTY"
    fi
fi
if [ -n "$RAN" ]; then
    ok "executed successfully in: $RAN"
else
    # The static-link check above is the substance of this gate; the execution run is
    # confirmation, and it needs either a live docker or root. Say so plainly rather
    # than reporting a pass that was never performed.
    printf '  \033[33mSKIP\033[0m execution check needs a running docker or root '
    printf '(re-run: sudo ./verify.sh)\n'
fi

# --------------------------------------------------------------------------- 8
gate "8. solver recovers the flag from dist/ alone"
START=$(date +%s)
SOLVE=$(python3 solver/solve.py dist 2>&1)
RC=$?
SECS=$(( $(date +%s) - START ))
if [ $RC -eq 0 ] && [[ $SOLVE == *"FLAG: $FLAG"* ]]; then
    if [ "$SECS" -lt 60 ]; then ok "solver recovered the flag in ${SECS}s"
    else bad "solver took ${SECS}s (>= 60s)"; fi
else
    bad "solver failed (exit $RC)"; echo "$SOLVE" | sed 's/^/      /'
fi
# The real test that the solver is self-contained: give it a tree with dist/ and
# solver/ and no src/ at all, the way a player sees it.
SANDBOX=$(mktemp -d)
cp -r dist solver "$SANDBOX/"
if (cd "$SANDBOX" && timeout 120 python3 solver/solve.py dist > solve.log 2>&1); then
    ok "solver works in a tree with no src/ (clean-checkout sandbox)"
else
    bad "solver failed without src/ present"; sed 's/^/      /' "$SANDBOX/solve.log"
fi
rm -rf "$SANDBOX"

# --------------------------------------------------------------------------- 9
gate "9. flag is consistent across challenge.yml, src/flag.txt and the binary"
YML=$(grep -oP '(?<=^  - ")[^"]+' challenge.yml | head -1)
if [ "$YML" = "$FLAG" ]; then ok "challenge.yml flag matches src/flag.txt"
else bad "challenge.yml has '$YML', src/flag.txt has '$FLAG'"; fi
if "$BIN" "$FLAG" | grep -q 'jutsu complete'; then ok "binary accepts src/flag.txt"
else bad "binary rejects src/flag.txt"; fi

# --------------------------------------------------------------------------- 10
gate "10. no flag chunk value in dist/samples/ filenames"
LEAK=0
for c in $(python3 -c "
import struct,sys
b='$BODY'.encode()
print(' '.join('%08X' % struct.unpack('<I', b[i:i+4])[0] for i in range(0, len(b), 4)))
"); do
    if ls dist/samples/ | grep -qi "$c"; then
        bad "sample filename contains chunk value $c"; LEAK=1
    fi
done
[ $LEAK -eq 0 ] && ok "sample filenames: $(ls dist/samples/ | tr '\n' ' ')"

# ---------------------------------------------------------------------------
printf '\n\033[1m%d passed, %d failed\033[0m\n' "$PASS" "$FAIL"
[ "$FAIL" -eq 0 ]
