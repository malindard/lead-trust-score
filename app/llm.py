# app/llm.py
import os
import json
import textwrap
import requests
from typing import Dict, Any
from dotenv import load_dotenv
load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "deepseek/deepseek-chat-v3-0324:free")

MAX_SNIPPET_CHARS = 600

def _shorten(text: str, limit: int = MAX_SNIPPET_CHARS) -> str:
    text = (text or "").strip()
    return text[:limit] + ("…" if len(text) > limit else "")

def _fallback_template(row: Dict[str, Any], site_text: str, tone: str = "concise") -> Dict[str, str]:
    """
    Deterministic, safe fallback used when no API key or on errors
    """
    company = row.get("company_name") or row.get("company") or row.get("domain") or "your team"
    name = (row.get("contact_name") or "").strip()
    first = name.split()[0] if name else ""
    title = row.get("title") or row.get("contact_title") or ""
    industry = (row.get("industry") or "").strip()

    subject = f"Idea for {company}" if company else "Quick introduction"
    greeting = f"Hi {first}," if first else "Hi there,"
    icp_phrase = industry.lower() if industry else "growth and outreach priorities"

    body = (
        f"{greeting}\n\n"
        f"I’m reaching out because teams like {company} often juggle {icp_phrase}. "
        f"Given your role as {title or 'a key leader'}, I thought a quick introduction might be useful. "
        f"We help companies reduce bounce risk, prioritize the right prospects, and improve reply rates—"
        f"without changing your existing tools or process.\n\n"
        f"Open to a brief chat this week to see if there’s a fit?\n\n"
        f"Best,\nYour Name"
    ).strip()

    return {"subject": subject, "body": body, "meta": "fallback_template"}

def _build_prompt(row: Dict[str, Any], site_text: str, style: str) -> str:
    """
    Minimal, structured prompt for reliable JSON output
    """
    company = row.get("company_name") or row.get("company") or ""
    domain = row.get("domain") or ""
    name = row.get("contact_name") or ""
    title = row.get("title") or row.get("contact_title") or ""
    industry = row.get("industry") or ""
    state = row.get("state") or ""
    snippet = _shorten(site_text)

    return textwrap.dedent(f"""
    You are a B2B SDR writing a first-touch outreach email.
    Output JSON with keys: subject, body. Do not add extra keys or commentary.

    Constraints:
    - 1 short subject line (<= 8 words), no emojis, no spammy words.
    - 7-10 sentence body, {style} tone, personalized but not creepy.
    - Use ONE specific observation from the website snippet if relevant.
    - Suggest a clear, low-friction CTA (15 min call or forward to the right person).
    - No hard claims, no attachments, no links unless referencing the company domain.
    - End with a professional closing greeting (e.g., "Best," or "Regards,") followed by a placeholder sender name.

    Lead context:
    - Company: {company} ({domain})
    - Industry: {industry}   State: {state}
    - Contact: {name} — {title}
    - Website snippet: <<< {snippet} >>>
    """)

def _call_openrouter(messages, model: str, temperature: float = 0.4, max_tokens: int = 450) -> str:
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "HTTP-Referer": "https://lead-trustscore.local",
        "X-Title": "Lead TrustScore Email Maker"
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    
    return data["choices"][0]["message"]["content"]

def draft_email(row: Dict[str, Any], site_text: str, style: str = "concise") -> Dict[str, str]:
    """
    Return: {"subject": str, "body": str, "meta": str}
    - Uses OpenRouter when OPENROUTER_API_KEY is set
    - Falls back to a deterministic template when not
    """
    if not OPENROUTER_API_KEY:
        return _fallback_template(row, site_text, tone=style)

    prompt = _build_prompt(row, site_text, style=style)
    messages = [
        {"role": "system", "content": "You write high-converting, respectful B2B outreach emails."},
        {"role": "user", "content": prompt}
    ]
    try:
        content = _call_openrouter(messages, OPENROUTER_MODEL)
        parsed = json.loads(content)
        subject = (parsed.get("subject") or "").strip()[:140]
        body = (parsed.get("body") or "").strip()
        if not subject or not body:
            return _fallback_template(row, site_text, tone=style)
        return {"subject": subject, "body": body, "meta": f"model={OPENROUTER_MODEL}"}
    except Exception:
        return _fallback_template(row, site_text, tone=style)
