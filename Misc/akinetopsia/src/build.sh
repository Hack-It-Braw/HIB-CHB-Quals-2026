#!/bin/sh
# Full rebuild + verification. Nothing ships unless the leak tests are green.
set -e
cd "$(dirname "$0")"

TIER=hard
NAME=akinetopsia

PY=python3
if ! $PY -c 'import numpy, PIL' 2>/dev/null; then
    [ -d .venv ] || python3 -m venv .venv
    .venv/bin/pip install --quiet --upgrade pip
    .venv/bin/pip install --quiet -r requirements.txt
    PY=.venv/bin/python
fi

FLAG=$(tr -d '\n' < src/flag.txt)
# src/flag.txt is the source of truth; challenge.yml must not drift from it.
grep -qF "\"$FLAG\"" challenge.yml || {
    echo "build.sh: flag in challenge.yml does not match src/flag.txt" >&2
    exit 1
}

rm -rf build dist/$NAME.zip
mkdir -p build dist

$PY src/generate.py --tier $TIER --flag "$FLAG" --out build/$TIER
$PY src/pack.py --build build/$TIER --out dist
$PY src/leaktest.py --tiers $TIER --build build --dist dist
$PY solver/solve.py dist/$NAME.zip --out solver/out --quiet

echo
echo "built dist/$NAME.zip - solver output in solver/out/"
