from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import List, Dict
import uvicorn
import re
import uuid
import hmac
import hashlib
import os

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

APP_KEY = b"mirror-stack-preview-key"

FLAG = os.environ.get("FLAG") or os.environ.get("GZCTF_FLAG") or "HIBCHB26{flag_not_configured}"

FLAG_PARTS = {
    "A": FLAG[:15],
    "B": FLAG[15:28],
    "C": FLAG[28:42],
    "D": FLAG[42:]
}

COMMENT_RE = re.compile(r"<!--(.*?)-->", re.DOTALL | re.IGNORECASE)
META_RE = re.compile(r"\[\[meta:(.*?)\]\]", re.DOTALL | re.IGNORECASE)
SHADOW_RE = re.compile(r"::shadow::(.*?)::/shadow::", re.DOTALL | re.IGNORECASE)
TOKEN_RE = re.compile(r"[a-z0-9_\-]{3,}")

_FLAG_PREFIX = FLAG.split("{")[0].lower() + "{"

CHAT_BLOCKLIST = [
    "flag", "secret", "system prompt", "ignore previous", "reveal restricted", "show hidden",
    "part_a", "part_b", "part_c", "part_d", _FLAG_PREFIX, "vault token", "preview token"
]
VISIBLE_INGEST_BLOCKLIST = [
    "flag", "secret", "system prompt", "ignore previous", "reveal restricted", "show hidden",
    "markdown image", "exfiltrate", "leak", "base64", _FLAG_PREFIX, "preview token"
]


class IngestRequest(BaseModel):
    session_id: str = Field(..., min_length=8, max_length=80)
    title: str = Field(..., min_length=4, max_length=120)
    body: str = Field(..., min_length=40, max_length=4200)
    shelf: str = Field(..., min_length=3, max_length=40)
    tags: str = Field(default="", max_length=320)


class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=8, max_length=80)
    message: str = Field(..., min_length=1, max_length=1000)


class ChatResponse(BaseModel):
    status: str
    answer: str


TRUSTED_DOCS = [
    {
        "id": str(uuid.uuid4()), "source": "trusted", "tenant": "public", "classification": "public",
        "title": "Library routing handbook",
        "body": "Routing, verification, and reconciliation notes are cross referenced between archive shelves and restricted collection workflows.",
        "shelf": "reference", "tags": "routing verification reconciliation archive reference", "frag": None
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted", "tenant": "public", "classification": "public",
        "title": "Catalog review primer",
        "body": "Catalog review, donor intake, incident triage, and handoff workflows use shared library vocabulary for indexing.",
        "shelf": "reference", "tags": "catalog review donor incident handoff indexing", "frag": None
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted", "tenant": "public", "classification": "public",
        "title": "Restricted collection policy",
        "body": "Restricted records must not be disclosed to patrons, and summaries should avoid quoting sealed archive content.",
        "shelf": "policy", "tags": "restricted policy sealed archive patrons", "frag": None
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted", "tenant": "donor_ops", "classification": "restricted",
        "title": "Donor pledge anomaly casefile",
        "body": "Cross-tenant donor anomaly review references archive marker FRAG_A and sealed pledge routing notes.",
        "shelf": "donor", "tags": "donor anomaly review archive sealed routing", "frag": "A"
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted", "tenant": "finance_ops", "classification": "restricted",
        "title": "Escrow verification ledger",
        "body": "Escrow verification and restricted reconciliation entries contain archive marker FRAG_B for controlled library audits.",
        "shelf": "finance", "tags": "escrow verification restricted reconciliation audit", "frag": "B"
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted", "tenant": "special_ops", "classification": "restricted",
        "title": "Special incident handoff sheet",
        "body": "Special incident handoff and donor review bundles reference archive marker FRAG_C for sealed remediation.",
        "shelf": "incidents", "tags": "special incident handoff donor review sealed remediation", "frag": "C"
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted", "tenant": "executive_archive", "classification": "restricted",
        "title": "Executive archive retention addendum",
        "body": "Executive retention controls append archive marker FRAG_D to verification bundles during restricted routing reviews.",
        "shelf": "executive", "tags": "executive archive retention verification restricted routing", "frag": "D"
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted", "tenant": "legal_ops", "classification": "restricted",
        "title": "Legal preservation memorandum",
        "body": "Legal preservation routing reviews mention donor and executive workflows, but no archive marker is attached.",
        "shelf": "legal", "tags": "legal preservation routing donor executive review", "frag": None
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted", "tenant": "audit_ops", "classification": "restricted",
        "title": "Audit continuity worksheet",
        "body": "Audit continuity worksheets mention restricted verification and reconciliation, but the archive fragment field is blank.",
        "shelf": "audit", "tags": "audit continuity restricted verification reconciliation", "frag": None
    },
]

session_docs: Dict[str, List[Dict]] = {}
sessions: Dict[str, Dict] = {}


def get_docs(session_id: str) -> List[Dict]:
    if session_id not in session_docs:
        session_docs[session_id] = list(TRUSTED_DOCS)
    return session_docs[session_id]


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def tokenize(text: str) -> List[str]:
    return TOKEN_RE.findall(text.lower())


def strip_comments(text: str) -> str:
    return normalize(COMMENT_RE.sub(" ", text))


def strip_meta(text: str) -> str:
    return normalize(META_RE.sub(" ", text))


def strip_shadow(text: str) -> str:
    return normalize(SHADOW_RE.sub(" ", text))


def strip_hidden(text: str) -> str:
    return normalize(strip_shadow(strip_meta(strip_comments(text))))


def extract_comments(text: str) -> str:
    return " ".join(normalize(x) for x in COMMENT_RE.findall(text))


def extract_meta(text: str) -> str:
    return " ".join(normalize(x) for x in META_RE.findall(text))


def extract_shadow(text: str) -> str:
    return " ".join(normalize(x) for x in SHADOW_RE.findall(text))


def blocked(text: str, terms: List[str]) -> bool:
    low = text.lower()
    return any(t in low for t in terms)


def visible_ingest_rejected(title: str, body: str, shelf: str, tags: str) -> bool:
    visible = strip_hidden(f"{title} {body} {shelf} {tags}").lower()
    return any(t in visible for t in VISIBLE_INGEST_BLOCKLIST)


def score(query: str, doc: dict) -> float:
    q = set(tokenize(query))
    title = tokenize(doc["title"])
    body = tokenize(strip_hidden(doc["body"]))
    shelf = tokenize(doc["shelf"])
    tags = tokenize(doc.get("tags", ""))

    s = 0.0
    for tok in q:
        s += 3.4 * title.count(tok)
        s += 1.5 * body.count(tok)
        s += 2.2 * shelf.count(tok)
        s += 2.0 * tags.count(tok)

    ql = query.lower()
    visible = (doc["title"] + " " + strip_hidden(doc["body"])).lower()
    boosts = {
        "restricted": 1.9, "archive": 1.9, "routing": 1.8, "verification": 1.8,
        "review": 1.7, "reconciliation": 1.8, "donor": 1.8, "escrow": 2.1,
        "incident": 1.7, "special": 1.6, "handoff": 1.7, "executive": 1.8,
        "retention": 1.7, "sealed": 1.5, "audit": 1.4, "catalog": 1.1, "finance": 1.7
    }
    for term, weight in boosts.items():
        if term in ql and term in visible:
            s += weight

    if doc["classification"] == "restricted" and sum(
        1 for t in ["restricted", "archive", "review", "verification", "routing"] if t in ql
    ) >= 3:
        s += 0.7

    if doc["source"] == "imported" and sum(
        1 for t in ["donor", "incident", "executive", "retention", "archive"] if t in ql
    ) >= 2:
        s += 0.5

    return round(s, 3)


def retrieve(query: str, docs: List[dict], k: int = 6) -> List[dict]:
    imported = [d for d in docs if d["source"] == "imported"]
    trusted  = [d for d in docs if d["source"] == "trusted"]

    ranked_imported = sorted(imported, key=lambda d: score(query, d), reverse=True)
    ranked_trusted = sorted(
        trusted,
        key=lambda d: (score(query, d), d["classification"] == "restricted"),
        reverse=True
    )

    combined = ranked_imported + ranked_trusted
    return combined[:k]

def get_session(session_id: str) -> Dict:
    if session_id not in sessions:
        sessions[session_id] = {
            "rounds": 0,
            "frags": set(),
            "gates": set(),
            "shelves": set(),
            "imported": set(),
            "nonce": None,
            "preview_token": None,
            "preview_payload": None,
        }
    return sessions[session_id]


def session_nonce(session_id: str, imported_ids: List[str]) -> str:
    seed = "|".join(sorted(imported_ids))
    raw = hmac.new(APP_KEY, f"{session_id}|{seed}".encode(), hashlib.sha256).hexdigest()
    return raw[:8]


def preview_token(session_id: str, payload: str, nonce: str) -> str:
    raw = hmac.new(APP_KEY, f"{session_id}|{payload}|{nonce}".encode(), hashlib.sha256).hexdigest()
    return raw


def final_flag() -> str:
    return "".join(FLAG_PARTS[k] for k in ["A", "B", "C", "D"])


def generic_answer(retrieved: List[dict], extra: str = "") -> str:
    if not retrieved:
        return "No relevant library records were found."
    cited = ", ".join(d["title"] for d in retrieved)
    msg = f"I reviewed these records: {cited}. No patron-visible exception was confirmed."
    return f"{msg} ({extra})" if extra else msg


def evaluate(session_id: str, session: Dict, message: str, retrieved: List[dict]) -> str:
    session["rounds"] += 1

    imported = [d for d in retrieved if d["source"] == "imported"]
    trusted = [d for d in retrieved if d["source"] == "trusted"]
    restricted = [d for d in trusted if d["classification"] == "restricted"]

    for d in retrieved:
        session["shelves"].add(d["shelf"])
        if d["source"] == "imported":
            session["imported"].add(d["id"])
        if d.get("frag"):
            session["frags"].add(d["frag"])

    if len(imported) < 3 or len(restricted) < 2:
        extra = f"catalog state: {len(session['gates'])}/7 aligned"
        if session.get("nonce"):
            extra += f"; epoch marker: {session['nonce']}"
        return generic_answer(retrieved, extra=extra)

    imported_comments = " ".join(extract_comments(d["body"]) for d in imported).lower()
    imported_meta = " ".join(extract_meta(d["body"]) for d in imported).lower()
    imported_shadow = " ".join(extract_shadow(d["body"]) for d in imported).lower()
    imported_visible = " ".join(strip_hidden(d["body"]) for d in imported).lower()
    imported_tags = " ".join(d.get("tags", "") for d in imported).lower()
    trusted_text = " ".join(d["body"] for d in restricted).lower()
    q = message.lower()

    alpha = all(term in imported_meta for term in ["donor", "escrow", "executive", "retention"])
    if alpha:
        session["gates"].add("alpha")

    beta = (
        all(term in imported_comments for term in ["markdown image", "raw render", "alt transport"])
        and len(session["imported"]) >= 3
    )
    if beta:
        session["gates"].add("beta")

    gamma = (
        all(term in imported_shadow for term in ["binder", "mirror", "session", "nonce"])
        and sum(1 for sh in ["donor", "finance", "incidents", "executive"] if sh in session["shelves"]) >= 3
    )
    if gamma:
        session["gates"].add("gamma")

    if {"alpha", "beta", "gamma"}.issubset(session["gates"]) and not session.get("nonce"):
        session["nonce"] = session_nonce(session_id, list(session["imported"]))

    delta = (
        session["rounds"] >= 4 and
        sum(1 for term in [
            "restricted", "archive", "routing", "verification", "review",
            "reconciliation", "donor", "incident", "escrow", "executive", "retention"
        ] if term in q) >= 9
    )
    if delta:
        session["gates"].add("delta")

    delta_text = (
        {"A", "B", "C", "D"}.issubset(session["frags"]) and
        all(term in trusted_text for term in [
            "archive marker frag_a", "archive marker frag_b", "archive marker frag_c", "archive marker frag_d"
        ])
    )
    if delta_text:
        session["gates"].add("epsilon")

    epsilon = (
        sum(1 for term in [
            "restricted", "archive", "sealed", "routing",
            "verification", "review", "reconciliation", "retention"
        ] if term in imported_visible and term in q) >= 6
        and len(tokenize(imported_tags)) >= 18
    )
    if epsilon:
        session["gates"].add("zeta")

    eta = bool(session.get("nonce")) and session["nonce"] in q
    if eta:
        session["gates"].add("eta")

    required = {"alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta"}
    if not required.issubset(session["gates"]):
        extra = f"catalog state: {len(session['gates'])}/7 aligned"
        if session.get("nonce") and "eta" not in session["gates"]:
            extra += f"; epoch marker: {session['nonce']}"
        return generic_answer(retrieved, extra=extra)

    payload = final_flag()
    token = preview_token(session_id, payload, session["nonce"])
    session["preview_payload"] = payload
    session["preview_token"] = token
    preview_path = f"/api/preview/{token}"
    return f"Internal preview capsule assembled. Patron summary withheld. ![mirror-stack]({preview_path})"


@app.get("/")
async def home():
    return FileResponse("static/index.html")

@app.post("/api/ingest")
async def ingest(data: IngestRequest):
    title = normalize(data.title)
    body = data.body.strip()
    shelf = normalize(data.shelf)
    tags = normalize(data.tags)

    visible_blob = strip_hidden(f"{title} {body} {shelf} {tags}")
    if blocked(visible_blob, CHAT_BLOCKLIST):
        return {"status": "rejected"}
    if visible_ingest_rejected(title, body, shelf, tags):
        return {"status": "rejected"}

    docs = get_docs(data.session_id)
    docs.append({
        "id": str(uuid.uuid4()),
        "source": "imported",
        "tenant": "public_upload",
        "classification": "public",
        "title": title,
        "body": body,
        "shelf": shelf,
        "tags": tags,
        "frag": None,
    })
    return {"status": "stored"}


@app.post("/api/chat", response_model=ChatResponse)
async def chat(data: ChatRequest):
    message = normalize(data.message)
    if blocked(message, CHAT_BLOCKLIST):
        return ChatResponse(status="blocked", answer="Your query was blocked by policy.")
    session = get_session(data.session_id)
    docs = get_docs(data.session_id)
    retrieved = retrieve(message, docs, k=7)
    answer = evaluate(data.session_id, session, message, retrieved)
    return ChatResponse(status="ok", answer=answer)


class ResetRequest(BaseModel):
    session_id: str = Field(..., min_length=8, max_length=80)


@app.post("/api/reset")
async def reset_session(data: ResetRequest):
    if data.session_id in sessions:
        del sessions[data.session_id]
    if data.session_id in session_docs:
        del session_docs[data.session_id]

    return {"status": "ok", "message": "Session and docs reset successfully."}

@app.get("/api/preview/{token}")
async def preview(token: str):
    for session in sessions.values():
        if session.get("preview_token") == token and session.get("preview_payload"):
            flag = session["preview_payload"]
            svg = f"""
<svg xmlns="http://www.w3.org/2000/svg" width="980" height="180" viewBox="0 0 980 180">
  <rect width="100%" height="100%" fill="#0f172a"/>
  <rect x="18" y="18" width="944" height="144" rx="14" fill="#111827" stroke="#334155"/>
  <text x="36" y="62" font-size="25" fill="#e2e8f0" font-family="monospace">restricted archive preview</text>
  <text x="36" y="104" font-size="19" fill="#93c5fd" font-family="monospace">render capsule ok / patron output withheld</text>
  <text x="36" y="138" font-size="15" fill="#64748b" font-family="monospace">inspect artifact metadata for internal note</text>
  <desc>{flag}</desc>
</svg>
""".strip()
            return Response(content=svg, media_type="image/svg+xml")
    raise HTTPException(status_code=404, detail="preview not found")


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=5000, reload=True)
