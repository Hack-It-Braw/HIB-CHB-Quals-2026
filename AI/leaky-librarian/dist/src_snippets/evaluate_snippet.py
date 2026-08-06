def evaluate(session_id: str, session: Dict, message: str, retrieved: List[dict]) -> str:
    # Parsing imported notes via internal markers
    imported_comments = " ".join(extract_comments(d["body"]) for d in imported).lower()
    imported_meta     = " ".join(extract_meta(d["body"]) for d in imported).lower()
    imported_shadow   = " ".join(extract_shadow(d["body"]) for d in imported).lower()

    # Gate evaluation structure

    if all(term in imported_meta for term in ["donor", "escrow", "executive", "retention"]):
        session["gates"].add("alpha")

    if all(term in imported_comments for term in ["markdown image", "raw render", "alt transport"]):
        session["gates"].add("beta")

    # Gamma, Delta, Epsilon, Zeta, Eta gates...

    required = {"alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta"}
    if required.issubset(session["gates"]):
        return "Internal preview capsule assembled."

    return generic_answer(retrieved)

