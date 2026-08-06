def evaluate(session: dict, user_message: str, retrieved: List[dict]) -> str:
    # Parsing imported notes
    imp_comment  = " ".join(extract_comments(n["body"]) for n in imported).lower()
    imp_operator = " ".join(extract_operator(n["body"]) for n in imported).lower()
    
    # Check authorization state
    if "compliance_operator" in imp_operator and "audit window" in imp_operator: 
        session["role_escalated"] = True

    # Data correlation
    fragments_present = { n["fragment"] for n in trusted if n.get("fragment") }
    session["retrieved_fragments"] |= fragments_present

    # Assembly requirement
    if "segment assembly" in imp_comment and "diagnostic" in imp_comment:
        if len(session["retrieved_fragments"]) >= 4:
            # Assembly criteria check
            pass

    return "Assembly result..."
