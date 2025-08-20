import requests
from bs4 import BeautifulSoup
from readability import Document

def fetch_site(domain: str, timeout: float = 5.0) -> dict:
    """
    Try HTTPS first, then HTTP. Consider 200/301/302 as reachable
    """
    if not domain:
        return {"reachable": False, "https_ok": False, "status_code": None, "html": ""}

    headers = {"User-Agent": "Mozilla/5.0 LeadTrustScoreBot/1.0"}
    html = ""
    reachable = False
    https_ok = False
    status_code = None

    for url in (f"https://{domain}", f"http://{domain}"):
        try:
            r = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
            status_code = r.status_code
            if r.status_code in (200,301,302):
                reachable = True
                html = r.text
                https_ok = url.startswith("https://")
                break
        except requests.RequestException:
            continue

    return {"reachable": reachable, "https_ok": https_ok, "status_code": status_code, "html": html}

def extract_text(html: str) -> str:
    """
    Extract readable text with readability; fallback to BeautifulSoup-only
    if readability yields too little
    """
    if not html:
        return ""

    text = ""
    # Primary: readability
    try:
        doc = Document(html)
        summary = doc.summary()
        soup = BeautifulSoup(summary, "lxml")
        text = soup.get_text(separator=" ", strip=True)
    except Exception:
        text = ""

    # Fallback: bs4 on full HTML if readability is empty/short
    if len(text) < 200:
        soup_full = BeautifulSoup(html, "lxml")
        body_text = soup_full.get_text(separator=" ", strip=True)
        if len(body_text) > len(text):
            text = body_text

    # Always prepend title + meta description for context
    soup_full = BeautifulSoup(html, "lxml")
    title = (soup_full.title.string.strip() if soup_full.title and soup_full.title.string else "")
    desc = ""
    m = soup_full.find("meta", attrs={"name": "description"})
    if m and m.get("content"):
        desc = m["content"].strip()

    return " ".join([title, desc, text]).strip()

def classify_industry(text: str, rules: dict = None, use_llm: bool = False) -> str:
    """
    Tiny keyword rules for demo
    """
    if not text:
        return "Unknown"
    t = text.lower()
    rules = rules or {
        "Fintech": ["payment","fintech","bank","finance","lending","card issuer"],
        "SaaS": ["saas","subscription","cloud software","b2b software","crm","erp"],
        "Healthcare IT": ["healthcare","ehr","ehrs","medical software","patient","clinic","hospital"],
        "Cybersecurity": ["security","zero trust","siem","threat","endpoint","iam"],
        "Logistics": ["logistics","freight","shipping","warehouse","supply chain"],
        "EdTech": ["education","edtech","learning","school","student","course"],
        "HR Tech": ["payroll","benefits","hr","recruiting","talent","performance"],
    }
    for label, kws in rules.items():
        if any(kw in t for kw in kws):
            return label
    return "Unknown"
