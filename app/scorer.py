import re
from typing import Dict, Tuple
from .config import SCORE_WEIGHTS, SENIORITY_TOKENS
from .email_utils import (
    is_valid_format, split_email, has_mx,
    is_free_mailbox, is_disposable, is_role_local, email_status
)

# --- Seniority & Function detection ---

SENIORITY_ALIASES = [
    r"\bco[-\s]?founder\b", r"\bfounder\b", r"\bowner\b",
    r"\bchief\b|\bcx[ou]\b|\bceo\b|\bcfo\b|\bcoo\b|\bcto\b|\bcmo\b|\bciso\b|\bcio\b",
    r"\bvp\b|\bvice\s*president\b|\bsvp\b|\bavp\b",
    r"\bdirector\b", r"\bhead\b|\bhead of\b",
    r"\blead\b", r"\bsr\.?\b|\bsenior\b"
]

FUNCTION_SYNONYMS = {
    "operations": ["operations","ops","oper"],
    "finance":    ["finance","financial","acct","accounting","fp&a","treasury"],
    "engineering":["engineering","engineer","eng","dev","developer","software"],
    "hr":         ["hr","human resources","people","talent","recruit"],
    "security":   ["security","infosec","secops","appsec"],
    "marketing":  ["marketing","growth","demand gen","brand","content"],
    "procurement":["procurement","purchasing","sourcing","buying"],
    "it":         ["it","information technology","systems","sysadmin"],
    "product":    ["product","pm","product manager","prod mgmt"],
    "data":       ["data","analytics","bi","ml","ai","science"]
}

def parse_seniority(title: str) -> bool:
    if not title:
        return False
    t = title.lower()
    return any(re.search(p, t) for p in SENIORITY_ALIASES)

def function_match(title: str, user_functions) -> bool:
    if not title or not user_functions:
        return False
    t = title.lower()
    tokens = set()
    for fn in user_functions:
        fn = fn.strip().lower()
        tokens.update(FUNCTION_SYNONYMS.get(fn, [fn]))
    return any(tok in t for tok in tokens)

# --- ICP keyword hit ---

def icp_hit(text: str, icp_keywords, row: Dict = None) -> bool:
    if not icp_keywords:
        return False
    candidates = []
    if text: candidates.append(text)
    if row:
        for k in ("industry","company_name","title"):
            v = (row.get(k) or "")
            if v: candidates.append(v)
    blob = " ".join(candidates).lower()
    return any(k in blob for k in icp_keywords)

# --- Email contribution (score + labels) ---

def compute_email_contrib(email: str) -> Tuple[int, list, dict]:
    score = 0
    reasons = []
    derived = {"email_status": "Unknown", "is_generic_email": False}

    if not email:
        return score, reasons, derived

    local, domain = split_email(email)
    fmt_ok = is_valid_format(email)
    mx_ok = has_mx(domain) if fmt_ok else False

    # Bonuses
    if fmt_ok and mx_ok:
        score += SCORE_WEIGHTS["email_mx_ok"]; reasons.append("MX OK")
        derived["email_status"] = "Valid"
    if not is_disposable(domain):
        score += SCORE_WEIGHTS["email_not_disposable"]; reasons.append("Not disposable")
    if not is_role_local(local):
        score += SCORE_WEIGHTS["email_not_generic"]; reasons.append("Not generic")

    # Penalties (stack even when MX OK)
    if is_role_local(local):
        score += SCORE_WEIGHTS["penalty_role_account"]; reasons.append("Role email")
        derived["is_generic_email"] = True
    if is_free_mailbox(domain):
        score += SCORE_WEIGHTS["penalty_free_mailbox"]; reasons.append("Free mailbox")
        if derived["email_status"] == "Unknown":
            derived["email_status"] = "Risky"

    # Final label for UI (consistent with helpers)
    derived["email_status"] = email_status(email)
    return score, reasons, derived

# --- Main scoring per row ---

def score_row(row: Dict, site_info: Dict, cfg: Dict):
    score = 0
    reasons = []
    derived = {
        "email_status": "Unknown",
        "domain_status": "Unknown",
        "industry": "Unknown",
        "title_seniority": "Unknown",
        "is_generic_email": False
    }

    # Email quality
    e_score, e_reasons, e_derived = compute_email_contrib(row.get("email",""))
    score += e_score; reasons += e_reasons; derived.update(e_derived)

    # Buyer fit
    title = (row.get("title") or "").strip()
    if title:
        if parse_seniority(title):
            score += SCORE_WEIGHTS["seniority_match"]; reasons.append("Senior title")
            derived["title_seniority"] = "Senior"
        if function_match(title, cfg.get("icp_functions", [])):
            score += SCORE_WEIGHTS["function_match"]; reasons.append("Function match")

    # Company signal
    text = site_info.get("text","") or ""
    if site_info.get("reachable"):
        score += SCORE_WEIGHTS["domain_reachable"]; reasons.append("Reachable")
        derived["domain_status"] = "Reachable"
        if site_info.get("https_ok"):
            score += SCORE_WEIGHTS["https_ok"]; reasons.append("HTTPS")
        if len(text) >= cfg.get("min_text_len", 500):
            score += SCORE_WEIGHTS["site_text_minlen"]; reasons.append(f"Text≥{cfg.get('min_text_len',500)}")
    else:
        derived["domain_status"] = "Unreachable" if site_info.get("status_code") else "Unknown"

    # ICP (text + CSV fields)
    if icp_hit(text, cfg.get("icp_keywords", []), row):
        score += SCORE_WEIGHTS["icp_keyword_hit"]; reasons.append("ICP keyword hit")

    # Region
    tgt = (cfg.get("target_state") or "").lower()
    if tgt and (row.get("state") or "").lower() == tgt:
        score += SCORE_WEIGHTS["region_match"]
        reasons.append(f"Region: {cfg['target_state']}")

    # Clamp to [0, 100]
    score = max(0, min(100, score))
    return score, reasons, derived
