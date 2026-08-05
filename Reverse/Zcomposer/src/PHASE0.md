# Phase 0 — actual API responses

Probed 2026-07-29 against `https://www.wikifunctions.org/w/api.php`.
Reproduce with `./probe.sh [p1|p2|p3|p4|p5|all]`.

Four assumptions in build spec v2 turned out to be wrong. They are marked
**SPEC WRONG** below. Two of them changed the build.

---

## P0.1 — the endpoint answers at all

```bash
curl -sG 'https://www.wikifunctions.org/w/api.php' \
  -H 'User-Agent: zcomposer-build/1.0 (https://hibchb.example; d4rv3sh@gmail.com)' \
  --data-urlencode 'action=wikilambda_function_call' \
  --data-urlencode 'format=json' \
  --data-urlencode 'wikilambda_function_call_zobject={"Z1K1":"Z7","Z7K1":"Z10012","Z10012K1":"abcdef"}'
```

`HTTP 200` in 0.58 s. Response (abridged — `Z22K2` carries ~2 KB of orchestration
metadata that is not otherwise interesting):

```json
{"wikilambda_function_call":{
  "success":"",
  "data":"{\"Z1K1\":\"Z22\",\"Z22K1\":\"fedcba\",\"Z22K2\":{ ...metadata... }}",
  "orchestratorHttpStatusCode":200}}
```

**SPEC WRONG (§3 P0.1).** The spec says the result is under
`query.wikilambda_function_call.Orchestrated.data`. There is no `query` wrapper
and no `Orchestrated` node: it is `wikilambda_function_call.data`, at the top
level. `zcomposer.c` does not JSON-parse, it scans for the escaped literal
`\"Z22K1\":`, so it is insensitive to the wrapper — but anyone writing a
reference client should know.

**`Z22K1` form.** It came back as a **bare escaped string** (`\"fedcba\"`), not
as `{"Z1K1":"Z6","Z6K1":"..."}`. `emit()` in `zcomposer.c` handles both anyway.

`Z22K2` metadata worth noting: `implementationType: Z14K3`,
`programmingLanguageVersion: QuickJS v0.5.0-alpha`, and — see P0.5 —
`functionCallCachedOn` / `functionCallCacheKey`.

---

## P0.2 — argument keys and order

```bash
curl -sG 'https://www.wikifunctions.org/w/api.php' \
  --data-urlencode 'action=wikilambda_fetch' --data-urlencode 'format=json' \
  --data-urlencode 'zids=Z10366|Z10047|Z12812|Z10012|Z10018|Z10944|Z10052|Z10124|Z10000' \
  --data-urlencode 'language=en'
```

`Z8K1` argument declarations, as returned:

| ZID | Label | Arguments | Returns |
|---|---|---|---|
| `Z10000` | join two strings | `Z10000K1` (Z6, *first string*), `Z10000K2` (Z6, *second string*) | Z6 |
| `Z10012` | reverse string | `Z10012K1` (Z6, *value*) | Z6 |
| `Z10018` | to uppercase | `Z10018K1` (Z6, *input string*) | Z6 |
| `Z10047` | to lowercase | `Z10047K1` (Z6, *Input String*) | Z6 |
| `Z10052` | remove regular spaces | `Z10052K1` (Z6, *Input String*) | Z6 |
| `Z10124` | SHA-256 | `Z10124K1` (Z6, *string*) | Z6 |
| `Z10366` | string to hex (UTF-8) | `Z10366K1` (Z6, *input*) | Z6 |
| `Z10944` | international morse code encode | `Z10944K1` (Z6, *input*) | Z6 |
| `Z12812` | **Caesar cipher (Latin alphabet)** | `Z12812K1` (Z6, *string*), `Z12812K2` (**Z13518**, *shift*) | Z6 |

### **SPEC WRONG (§4 stage 3) — `Z12812` cannot be used. This changed the build.**

The spec assumes `Z12812` takes *"a text, a shift, and an alphabet"*. It does
not. It takes **two** arguments, and it is hard-wired to the **Latin** alphabet:

* there is no third argument to pass `0123456789abcdef` into;
* `Z12812K2` is a `Z13518` (*Natural number*), not a string;
* applied to a hex string it would rotate `a`–`f` out of the hex alphabet
  entirely (`a`+7 → `h`) and leave `0`–`9` untouched — the result is not
  16-symbol and `Z10944` could not morse-encode it.

Took the spec's own §3 fallback: **`Z14613` *replace character set***.

| ZID | Label | Arguments | Returns |
|---|---|---|---|
| `Z14613` | replace character set | `Z14613K1` (Z6, *Text*), `Z14613K2` (Z6, *old alphabet*), `Z14613K3` (Z6, *new alphabet*) | Z6 |

> *replaces each character of the first string that appears in the second string
> with the corresponding character in the third string*

That is exactly a 16 → 16 map, so Caesar-7 over `0123456789abcdef` is expressed
as `old = "0123456789abcdef"`, `new = "789abcdef0123456"`. The plaintext
semantics are identical to the spec's intent, so §5's `ref.py` and §6's vectors
are unaffected — verified in P0.4.

Also fetched, as insurance: `Z10075` *replace all substrings*
(`K1` input, `K2` substring, `K3` replacement) and `Z13781` *natural number to
hexadecimal* (`K1`, Z13518). Neither was needed.

### **SPEC WRONG (§4 skeleton) — the outer join's key**

The spec's skeleton uses `Z10000K3` for the outer join's second argument and
flags its own doubt. Confirmed: *join two strings* takes exactly `Z10000K1` and
`Z10000K2`. There is no `Z10000K3`. The shipped composition nests two joins,
each using `K1`/`K2`.

---

## P0.3 — case behaviour

| Call | Result |
|---|---|
| `Z10366("HIBCHB26{th3}")` | `48494243484232367b7468337d` |
| `Z10944("abc")` | `.- -... -.-.` |
| `Z10944("ABC")` | `.- -... -.-.` |
| `Z10944("0189")` | `----- .---- ---.. ----.` |
| `Z10944("7f0a")` | `--... ..-. ----- .-` |
| `Z14613("0123456789abcdef","0123456789abcdef","789abcdef0123456")` | `789abcdef0123456` |
| `Z10052("a b  c")` | `abc` |
| `Z10124("abc")` | `ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad` |
| `Z10018("abc0f")` | `ABC0F` |
| `Z10000("x","\|y")` | `x\|y` |

Findings:

* **`Z10366` returns lowercase.** So stage 2 (`Z10047` *to lowercase*) is a
  genuine no-op. Kept as a defensive guard, as the spec intends.
* **`Z10944` is case-insensitive** — `abc` and `ABC` give identical output, and
  there is no trailing space. So stage 5 (`Z10018` *to uppercase*) is also a
  genuine no-op. Kept.
* `Z10944` emits single-space-separated tokens and the standard ITU table, which
  matches `ref.py`'s `MORSE` dict exactly. No re-derivation of §6 needed.
* **`Z10052` strips all spaces**, including runs — the lossy stage behaves as
  required, so the `Z10075` fallback is unnecessary.

---

## P0.4 — nesting depth and timeout

**This is the probe the spec expected to fail. It passed.**

The full 9-node composition is a 574-byte ZObject and is accepted in a single
GET. Timings across all runs: **1.61 s cold, 0.34–0.78 s warm.** No depth limit
was hit, no timeout.

```
Z22K1 = ....-..-..-.-....--..-....-.....-..-....-.-.--....-.....-..-....-.-..-.-...
        .-..-.-..-....-.-..-.--.-...-..--....-...---..-....--....-....-.--..-....
        -.-..-.-..-.-..-......---.-...-----..-----.-.....-.-....--...----.-...---
        ---.....-.-...|65a5315c39afc0358fcf88b4ddb5c2159fa5d8f3de48cab0cca9559db3
        403d33
```

(300 characters, on one line in `dist/out.txt`.)

**The live API output is byte-identical to §6's published vector**, so the
Z14613 substitution from P0.2 is semantically equivalent to the spec's intended
Caesar stage, and `ref.py` needs no correction. `make` runs `ref.py --verify`
against the real `dist/out.txt` and it passes.

**§4.1 fallback is NOT in effect.** One request per run.

---

## P0.5 — rate-limit headroom

30 sequential full-composition calls, 1 s delay, proper User-Agent:

```
req  1: HTTP 200 ... req 30: HTTP 200
```

**30 × HTTP 200. Zero 429s. No `Retry-After` header on any response.**
Latency settled at ~0.35 s after the first call.

No throttling observed, so the NAT concern in the spec does not materialise at
this volume. Two reasons to stay relaxed about the whole venue behind one IP:

1. The orchestrator **caches function calls** — `Z22K2` carries
   `functionCallCachedOn` and a `functionCallCacheKey`
   (`WikiLambdaFunctionCall:#eadb8715…`). Every player running the binary on the
   *same* input hits the same cache key, so identical requests are cheap
   upstream. The drop from 1.6 s to 0.35 s is this cache warming.
2. `out.txt` is solvable entirely offline, and the challenge description says
   so. The network is a discovery aid, not a dependency.

`zcomposer.c` still implements the §7.4 contract (honour `Retry-After`, one
retry, then the offline message and exit 2) — it is simply untriggered here.

---

## Summary of deviations from the spec

| # | Spec said | Reality | Action |
|---|---|---|---|
| 1 | result under `query.…Orchestrated.data` | `wikilambda_function_call.data`, top level | documented; client scans for `\"Z22K1\":` |
| 2 | `Z12812` takes text + shift + alphabet | takes text + natural-number shift, **Latin only** | **replaced with `Z14613`** (spec's own fallback) |
| 3 | outer join uses `Z10000K3` | only `K1`/`K2` exist | nested two joins, both `K1`/`K2` |
| 4 | P0.4 deep nesting likely to fail | works in one GET, ~0.4 s warm | §4.1 fallback not used |

Stages 2 (`Z10047`) and 5 (`Z10018`) are confirmed no-ops, exactly as §4
predicted. They stay in the composition: they cost nothing and they add two more
ZIDs for a player to look up.
