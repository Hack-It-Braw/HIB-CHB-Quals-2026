#!/bin/sh
# Runs INSIDE the build container (ubuntu:22.04 + LLVM 15). Everything lands in /work/build.
#
# Do not pass -DHAND_* flags here unless you pass the *same* flag to both the pass plugin
# (step 1) and hand_png_helper.bc (step 2) -- otherwise the compile-time PNG and the
# runtime PNG disagree and no input is ever accepted.
set -eu

J=/work/src/vendor/llvm-jutsu
B=/work/build; mkdir -p "$B"; cd "$B"

python3 /work/src/gen_seals.py /work/src/flag.txt "$B/seals.h"

# 1. the pass plugin (needs lodepng for compile-time PNG generation)
echo "[1/6] building llvm-jutsu.so"
clang++ $(llvm-config --cxxflags) -fPIC -shared -O3 \
        -o llvm-jutsu.so "$J/llvm-jutsu.cpp" "$J/lodepng.cpp" \
        $(llvm-config --ldflags --system-libs --libs all)

# 2. runtime bitcode (NOT obfuscated)
echo "[2/6] building runtime bitcode"
clang++ -O2 -emit-llvm -c -o lodepng.bc "$J/lodepng.cpp"
clang++ -O2 -emit-llvm -c -o hand.bc    "$J/hand_png_helper.cpp"

# 3. challenge TU -> IR at -O0 so the constants survive as ConstantInt
echo "[3/6] compiling chall.c to IR"
clang -O0 -emit-llvm -S -I "$B" -o chall.ll /work/src/chall.c

# 4. the jutsu (log line "Found N i32 comparisons" MUST say 4)
echo "[4/6] running the jutsu"
opt -load-pass-plugin=./llvm-jutsu.so -passes=llvm-jutsu -o chall.bc chall.ll 2>&1 | tee jutsu.log

if ! grep -q 'Found 4 i32 comparisons' jutsu.log; then
    echo "FATAL: pass did not transform exactly 4 comparisons:" >&2
    cat jutsu.log >&2
    echo "--- candidate icmps in chall.ll ---" >&2
    grep -n 'icmp \(eq\|ne\) i32' chall.ll >&2 || true
    exit 1
fi

# 5. link + optimise + emit
echo "[5/6] linking"
llvm-link chall.bc lodepng.bc hand.bc -o linked.bc
opt -O2 -o final.bc linked.bc

# libstdc++/libgcc are linked statically so the artifact runs on a bare ubuntu:22.04
# (fully -static is attempted first; glibc's static build warns and we fall back).
if clang -O2 -static final.bc -o kuji-in -lstdc++ -lm 2>static.log; then
    echo "      linked -static"
else
    echo "      -static failed, falling back to dynamic glibc (see build/static.log)"
    clang -O2 final.bc -o kuji-in -lm -static-libstdc++ -static-libgcc -lstdc++
fi
strip kuji-in

# 6. teaching samples (plain compile, no LLVM plugin involved)
echo "[6/6] rendering teaching samples"
mkdir -p png
clang++ -O2 -I "$J" -o gen_samples /work/src/gen_samples.cpp "$J/lodepng.cpp"
./gen_samples

echo "build done:"
ls -l kuji-in
file kuji-in
