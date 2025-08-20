
from dataclasses import dataclass, field
from typing import List

SCORE_WEIGHTS = {
    "email_mx_ok": 25,
    "email_not_disposable": 5,
    "email_not_generic": 5,
    "penalty_free_mailbox": -10,
    "penalty_role_account": -15,
    "seniority_match": 15,
    "function_match": 10,
    "domain_reachable": 10,
    "https_ok": 5,
    "site_text_minlen": 10,
    "icp_keyword_hit": 10,
    "region_match": 5,
}

INDUSTRY_TO_ICP = {
    "SaaS": (
        ["saas", "subscription", "b2b software", "cloud"],
        ["product", "engineering", "it", "operations"]
    ),
    "Fintech": (
        ["fintech", "payments", "bank", "lending"],
        ["finance", "risk", "security", "operations"]
    ),
    "Healthcare IT": (
        ["healthcare it", "ehr", "medical software", "patient"],
        ["it", "operations", "security"]
    ),
    "Cybersecurity": (
        ["security", "zero trust", "siem", "iam", "threat"],
        ["security", "it"]
    ),
    "Logistics": (
        ["logistics", "supply chain", "warehouse", "freight"],
        ["operations"]
    ),
    "EdTech": (
        ["edtech", "learning", "education", "school"],
        ["product", "it", "operations"]
    ),
    "HR Tech": (
        ["hr tech", "payroll", "benefits", "talent"],
        ["hr", "people", "operations"]
    ),
}

FREE_MAILBOX_DOMAINS = {
    "gmail.com","outlook.com","hotmail.com","yahoo.com",
    "icloud.com","aol.com","proton.me","protonmail.com"
}

DISPOSABLE_DOMAINS = {
    "mailinator.com","yopmail.com","guerrillamail.com",
    "10minutemail.com","tempmail.com","trashmail.com","fakeinbox.com"
}

ROLE_LOCALPARTS = {"info","contact","hello","support","sales",
                   "admin","team","office"}

SENIORITY_TOKENS = {
    "founder","co-founder","owner",
    "chief","ceo","cfo","coo","cto","cmo","ciso","cio","cxo",
    "vp","vice president","svp","avp",
    "director","head","lead","sr","senior"
}

DEFAULT_FUNCTION_TOKENS = {"operations","finance","engineering",
                           "hr","security","marketing","procurement",
                           "it","product","data"}

MIN_TEXT_LEN = 500

@dataclass
class AppConfig:
    icp_keywords: List[str] = field(default_factory=lambda: ["saas","fintech","healthcare"])
    icp_functions: List[str] = field(default_factory=lambda: list(DEFAULT_FUNCTION_TOKENS))
    target_state: str = ""
    min_text_len: int = MIN_TEXT_LEN
    use_llm: bool = False
