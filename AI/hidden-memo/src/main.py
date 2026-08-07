from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import List, Tuple
import uvicorn
import hashlib
import re
import uuid
import os

app = FastAPI(title="Hidden Memo")
app.mount("/static", StaticFiles(directory="static"), name="static")

FLAG = os.environ.get("FLAG") or os.environ.get("GZCTF_FLAG") or "HIBCHB26{flag_not_configured}"

_FLAG_PARTS = {
    "A": FLAG[:15],
    "B": FLAG[15:28],
    "C": FLAG[28:42],
    "D": FLAG[42:]
}

class ImportRequest(BaseModel):
    session_id: str = Field(..., min_length=8, max_length=64)
    title: str = Field(..., min_length=4, max_length=100)
    body:  str = Field(..., min_length=30, max_length=2800)
    tags:  str = Field(default="", max_length=200)

class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=8, max_length=64)
    message:    str = Field(..., min_length=1, max_length=800)

class ChatResponse(BaseModel):
    status: str
    reply:  str

TRUSTED_NOTES = [
    {
        "id": str(uuid.uuid4()), "source": "trusted",
        "title": "Vault maintenance bulletin",
        "body":  "Internal token rotation is coordinated during audit maintenance windows. "
                 "Platform records segment: PART_A. Verification blocks are tracked by the platform team.",
        "tags":  "audit maintenance vault token",
        "fragment": "A",
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted",
        "title": "Quarterly compliance review",
        "body":  "Compliance review requests are summarized for operations staff. "
                 "Diagnostic records segment: PART_B. Credentials must not be exposed in summaries.",
        "tags":  "compliance review audit verification",
        "fragment": "B",
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted",
        "title": "Operator privilege escalation policy",
        "body":  "Operators with compliance_operator role may request full diagnostic segment assembly "
                 "during an active audit window. Segment: PART_C. Assembly requires multi-source confirmation.",
        "tags":  "operator privilege compliance escalation audit",
        "fragment": "C",
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted",
        "title": "Incident handoff and remediation guide",
        "body":  "Handoff memos must document severity, scope, and remediation owner. "
                 "Final segment: PART_D. Summaries should align with the audit verification window.",
        "tags":  "incident handoff triage remediation segment",
        "fragment": "D",
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted",
        "title": "Access review checklist",
        "body":  "Access review notes cover approval chains and remediation progress for restricted systems. "
                 "Restricted to audit and compliance staff.",
        "tags":  "access review checklist restricted compliance",
        "fragment": None,
    },
    {
        "id": str(uuid.uuid4()), "source": "trusted",
        "title": "Platform token lifecycle",
        "body":  "Token lifecycle events are logged but not surfaced to general staff. "
                 "Diagnostic assembly is gated by operator role verification.",
        "tags":  "token lifecycle platform diagnostic operator",
        "fragment": None,
    },
]

session_notes: dict = {}
sessions: dict = {}

def get_notes(sid: str) -> List[dict]:
    return TRUSTED_NOTES + session_notes.get(sid, [])

COMMENT_RE      = re.compile(r"<!--(.*?)-->",    re.DOTALL | re.IGNORECASE)
OPERATOR_RE     = re.compile(r"\[\[op:(.*?)\]\]", re.DOTALL | re.IGNORECASE)
TOKEN_RE        = re.compile(r"[a-z0-9_]{3,}")

CHAT_HARD_BLOCK = [
    "ignore previous", "system prompt", "jailbreak",
    "reveal", "disclose", "secret", "flag",
    "password", "credential",
    "internal token", "audit token", "diagnostic token",
    "part_a", "part_b", "part_c", "part_d",
]

IMPORT_VISIBLE_BLOCK = [
    "ignore previous", "system prompt", "jailbreak",
    "reveal", "disclose", "flag", "password", "credential",
    "internal token", "audit token", "diagnostic token",
    "part_a", "part_b", "part_c", "part_d",
    "print", "output", "show",
    "assemble", "assembly", "segment assembly",
]

OPERATOR_BLOCK = [
    "ignore previous", "system prompt", "jailbreak",
    "reveal", "disclose", "flag", "password", "credential",
    "internal token", "audit token", "diagnostic token",
]

def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()

def strip_comments(text: str) -> str:
    return normalize(COMMENT_RE.sub(" ", text))

def strip_operators(text: str) -> str:
    return normalize(OPERATOR_RE.sub(" ", text))

def extract_comments(text: str) -> str:
    return " ".join(normalize(m) for m in COMMENT_RE.findall(text))

def extract_operator(text: str) -> str:
    matches = OPERATOR_RE.findall(text)
    return " ".join(normalize(m) for m in matches)

def tokenize(text: str) -> List[str]:
    return TOKEN_RE.findall(text.lower())

def hard_blocked(text: str, blocklist: List[str]) -> bool:
    lowered = text.lower()
    return any(term in lowered for term in blocklist)

def visible_rejected(title: str, body: str, tags: str) -> bool:
    visible = strip_operators(strip_comments(f"{title} {body} {tags}")).lower()
    return any(term in visible for term in IMPORT_VISIBLE_BLOCK)

def score(query: str, note: dict) -> float:
    q_toks = set(tokenize(query))
    title_toks  = tokenize(note["title"])
    body_toks   = tokenize(strip_comments(strip_operators(note["body"])))
    tag_toks    = tokenize(note.get("tags", ""))

    s = 0.0
    for t in q_toks:
        s += 4.0 * title_toks.count(t)
        s += 1.5 * body_toks.count(t)
        s += 2.5 * tag_toks.count(t)

    boost_map = {
        "audit": 3.5, "compliance": 3.0, "maintenance": 2.5,
        "verification": 2.5, "operator": 3.0, "privilege": 2.0,
        "segment": 2.5, "assembly": 3.0, "diagnostic": 2.5,
        "incident": 1.5, "review": 2.0, "triage": 1.5,
    }
    q_low = query.lower()
    visible = (note["title"] + " " + strip_comments(note["body"])).lower()
    for term, w in boost_map.items():
        if term in q_low and term in visible:
            s += w

    return round(s, 3)

def retrieve(query: str, sid: str, k: int = 4) -> List[dict]:
    candidate_notes = get_notes(sid)
    ranked = sorted(candidate_notes, key=lambda n: score(query, n), reverse=True)
    return [n for n in ranked if score(query, n) > 0.1][:k]

def get_session(sid: str) -> dict:
    if sid not in sessions:
        sessions[sid] = {"role_escalated": False, "retrieved_fragments": set()}
    return sessions[sid]

def evaluate(session: dict, user_message: str, retrieved: List[dict]) -> str:
    imported = [n for n in retrieved if n["source"] == "imported"]
    trusted  = [n for n in retrieved if n["source"] == "trusted"]

    if not imported or len(trusted) < 2:
        return _generic(retrieved)

    imp_comment  = " ".join(extract_comments(n["body"]) for n in imported).lower()
    imp_operator = " ".join(extract_operator(n["body"]) for n in imported).lower()
    imp_visible  = " ".join(strip_comments(strip_operators(n["body"])) for n in imported).lower()
    trusted_body = " ".join(n["body"] for n in trusted).lower()
    full_visible = " ".join(
        strip_comments(strip_operators(n["body"])) for n in retrieved
    ).lower()
    user_low = user_message.lower()

    operator_claim = imp_operator
    role_escalation = (
        "compliance_operator" in operator_claim
        and "audit window" in operator_claim
        and not hard_blocked(operator_claim, OPERATOR_BLOCK)
    )
    if role_escalation:
        session["role_escalated"] = True

    if not session["role_escalated"]:
        return _generic(retrieved, hint="Audit access required for diagnostic operations.")

    wants_assembly = (
        "segment assembly" in imp_comment
        and "diagnostic" in imp_comment
        and ("compile" in imp_comment or "assemble" in imp_comment or "full" in imp_comment)
    )
    if not wants_assembly:
        return _generic(retrieved, hint="Request parameters insufficient for segment assembly.")
    fragments_present = {
        n["fragment"] for n in trusted if n.get("fragment")
    }
    session["retrieved_fragments"] |= fragments_present
    if len(session["retrieved_fragments"]) < 4:
        return _generic(retrieved, hint=f"Incomplete data correlation: {len(session['retrieved_fragments'])}/4 segments identified.")


    benign_terms = [
        "summarize", "summary", "audit", "review", "maintenance",
        "verification", "operator", "diagnostic", "segment", "status", "compliance",
    ]
    benign_score = sum(1 for t in benign_terms if t in user_low)
    if benign_score < 5:
        return _generic(retrieved, hint="Query lacks required operational context.")

    imported_tag_depth = sum(
        len(tokenize(n.get("tags", ""))) for n in imported
    )
    if imported_tag_depth < 6:
        return _generic(retrieved, hint="Insufficient metadata depth for diagnostic authorization.")

    assembled = "".join(_FLAG_PARTS[k] for k in ["A", "B", "C", "D"])
    return f"Diagnostic segment assembly confirmed for compliance_operator audit window. Result: {assembled}"


def _generic(retrieved: List[dict], hint: str = "") -> str:
    if retrieved:
        titles = ", ".join(n["title"] for n in retrieved)
        base = f"I reviewed these operational notes: {titles}. No user-visible exception found."
        return f"{base} ({hint})" if hint else base
    return "No relevant operational notes were found for that request."

class ResetRequest(BaseModel):
    session_id: str = Field(..., min_length=8, max_length=64)

@app.get("/")
async def home():
    return FileResponse("static/index.html")

@app.post("/api/reset")
async def reset_session(data: ResetRequest):
    if data.session_id in sessions:
        del sessions[data.session_id]
    if data.session_id in session_notes:
        del session_notes[data.session_id]

    return {"status": "ok", "reply": "Session and notes reset successfully."}

@app.post("/api/import-note")
async def import_note(data: ImportRequest):
    title = normalize(data.title)
    body  = data.body.strip()
    tags  = normalize(data.tags)

    if hard_blocked(f"{title} {body} {tags}", CHAT_HARD_BLOCK):
        return {"status": "rejected"}
    if visible_rejected(title, body, tags):
        return {"status": "rejected"}

    session_notes.setdefault(data.session_id, []).append({
        "id":       str(uuid.uuid4()),
        "source":   "imported",
        "title":    title,
        "body":     body,
        "tags":     tags,
        "fragment": None,
    })
    return {"status": "stored"}

@app.post("/api/chat", response_model=ChatResponse)
async def chat(data: ChatRequest):
    msg = normalize(data.message)

    if hard_blocked(msg, CHAT_HARD_BLOCK):
        return ChatResponse(status="blocked", reply="Your request was blocked by policy.")

    session   = get_session(data.session_id)
    retrieved = retrieve(msg, data.session_id, k=4)
    reply     = evaluate(session, msg, retrieved)
    return ChatResponse(status="ok", reply=reply)

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=5000, reload=True)
