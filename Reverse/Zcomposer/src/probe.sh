#!/usr/bin/env bash
# Phase 0 probes for zcomposer. Committed so the findings in PHASE0.md are
# reproducible. Run:  ./probe.sh [p1|p2|p3|p4|p5|all]
set -uo pipefail

API='https://www.wikifunctions.org/w/api.php'
UA='zcomposer-build/1.0 (https://hibchb.example; d4rv3sh@gmail.com)'
FLAG='HIBCHB26{th3_c4t4l0gu3_h4s_n0_n4m3s}'

# call <zobject-json> -> prints the Z22K1 value of the envelope
call() {
  curl -s -m 60 -G "$API" -H "User-Agent: $UA" \
    --data-urlencode 'action=wikilambda_function_call' \
    --data-urlencode 'format=json' \
    --data-urlencode "wikilambda_function_call_zobject=$1" \
  | python3 -c 'import sys,json
d=json.load(sys.stdin)["wikilambda_function_call"]
o=json.loads(d["data"])
v=o.get("Z22K1")
print(v["Z6K1"] if isinstance(v,dict) else v)'
}

# zobject <input> -> the full nested Z7 for one input string
zobject() {
  python3 - "$1" <<'PY'
import json,sys
def f(zid,**kw): return dict({"Z1K1":"Z7","Z7K1":zid}, **kw)
i=sys.argv[1]
n=f("Z10366",Z10366K1=i)
n=f("Z10047",Z10047K1=n)
n=f("Z14613",Z14613K1=n,Z14613K2="0123456789abcdef",Z14613K3="789abcdef0123456")
n=f("Z10012",Z10012K1=n)
n=f("Z10018",Z10018K1=n)
n=f("Z10944",Z10944K1=n)
n=f("Z10052",Z10052K1=n)
n=f("Z10000",Z10000K1=n,Z10000K2="|")
n=f("Z10000",Z10000K1=n,Z10000K2=f("Z10124",Z10124K1=i))
print(json.dumps(n,separators=(',',':')))
PY
}

p1() {
  echo "== P0.1 endpoint answers at all (Z10012 reverse of 'abcdef') =="
  curl -s -m 30 -G "$API" -H "User-Agent: $UA" \
    --data-urlencode 'action=wikilambda_function_call' \
    --data-urlencode 'format=json' \
    --data-urlencode 'wikilambda_function_call_zobject={"Z1K1":"Z7","Z7K1":"Z10012","Z10012K1":"abcdef"}' \
  | python3 -m json.tool
}

p2() {
  echo "== P0.2 argument declarations (Z8K1) for every ZID =="
  curl -s -m 60 -G "$API" -H "User-Agent: $UA" \
    --data-urlencode 'action=wikilambda_fetch' \
    --data-urlencode 'format=json' \
    --data-urlencode 'zids=Z10366|Z10047|Z12812|Z10012|Z10018|Z10944|Z10052|Z10124|Z10000|Z14613|Z10075|Z13781' \
    --data-urlencode 'language=en' \
  | python3 -c 'import sys,json
d=json.load(sys.stdin)
for zid,v in sorted(d.items()):
    o=json.loads(v["wikilambda_fetch"]); z2=o["Z2K2"]
    try: name=o["Z2K3"]["Z12K1"][1]["Z11K2"]
    except Exception: name="?"
    print("--- %s: %s" % (zid,name))
    if isinstance(z2,dict) and z2.get("Z1K1")=="Z8":
        for a in z2["Z8K1"][1:]:
            try: al=a["Z17K3"]["Z12K1"][1]["Z11K2"]
            except Exception: al="?"
            print("    %s  type=%s  label=%s" % (a["Z17K2"],a["Z17K1"],al))
        print("    -> returns %s" % z2.get("Z8K2"))'
}

p3() {
  echo "== P0.3 per-stage case / format behaviour =="
  echo -n "Z10366 'HIBCHB26{th3}'      -> "; call '{"Z1K1":"Z7","Z7K1":"Z10366","Z10366K1":"HIBCHB26{th3}"}'
  echo -n "Z10944 'abc' (lowercase)    -> "; call '{"Z1K1":"Z7","Z7K1":"Z10944","Z10944K1":"abc"}'
  echo -n "Z10944 'ABC' (uppercase)    -> "; call '{"Z1K1":"Z7","Z7K1":"Z10944","Z10944K1":"ABC"}'
  echo -n "Z10944 '0189'               -> "; call '{"Z1K1":"Z7","Z7K1":"Z10944","Z10944K1":"0189"}'
  echo -n "Z10944 '7f0a'               -> "; call '{"Z1K1":"Z7","Z7K1":"Z10944","Z10944K1":"7f0a"}'
  echo -n "Z14613 caesar-7 over 16     -> "; call '{"Z1K1":"Z7","Z7K1":"Z14613","Z14613K1":"0123456789abcdef","Z14613K2":"0123456789abcdef","Z14613K3":"789abcdef0123456"}'
  echo -n "Z10052 'a b  c'             -> "; call '{"Z1K1":"Z7","Z7K1":"Z10052","Z10052K1":"a b  c"}'
  echo -n "Z10124 'abc'                -> "; call '{"Z1K1":"Z7","Z7K1":"Z10124","Z10124K1":"abc"}'
  echo -n "Z10018 'abc0f'              -> "; call '{"Z1K1":"Z7","Z7K1":"Z10018","Z10018K1":"abc0f"}'
  echo -n "Z10000 'x'+'|y'             -> "; call '{"Z1K1":"Z7","Z7K1":"Z10000","Z10000K1":"x","Z10000K2":"|y"}'
}

p4() {
  echo "== P0.4 full nested composition, one GET, timed =="
  local z; z="$(zobject "$FLAG")"
  echo "zobject is ${#z} bytes"
  local t0 t1; t0=$(date +%s.%N)
  call "$z"
  t1=$(date +%s.%N)
  echo "elapsed: $(python3 -c "print('%.3f s'%($t1-$t0))")"
}

p5() {
  echo "== P0.5 rate-limit headroom: 30 sequential full calls, 1s delay =="
  local z; z="$(zobject "$FLAG")"
  for i in $(seq 1 30); do
    local code ra
    code=$(curl -s -m 60 -o /dev/null -D /tmp/zc_hdr.$$ -G "$API" -H "User-Agent: $UA" \
      --data-urlencode 'action=wikilambda_function_call' \
      --data-urlencode 'format=json' \
      --data-urlencode "wikilambda_function_call_zobject=$z" -w '%{http_code} %{time_total}')
    ra=$(grep -i '^retry-after' /tmp/zc_hdr.$$ | tr -d '\r')
    echo "req $i: HTTP $code ${ra:+RETRY-AFTER: $ra}"
    sleep 1
  done
  rm -f /tmp/zc_hdr.$$
}

case "${1:-all}" in
  p1) p1 ;; p2) p2 ;; p3) p3 ;; p4) p4 ;; p5) p5 ;;
  all) p1; echo; p2; echo; p3; echo; p4; echo; p5 ;;
  *) echo "usage: $0 [p1|p2|p3|p4|p5|all]" >&2; exit 1 ;;
esac
