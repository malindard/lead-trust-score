import re
from functools import lru_cache
from dns import resolver, exception
from .config import FREE_MAILBOX_DOMAINS, DISPOSABLE_DOMAINS, ROLE_LOCALPARTS

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

def is_valid_format(email: str) -> bool:
    if not email or "@" not in email:
        return False
    return EMAIL_REGEX.match(email.strip()) is not None

def split_email(email: str):
    if not email or "@" not in email:
        return "",""
    local, domain = email.lower().strip().split("@",1)
    return local, domain

@lru_cache(maxsize=5000)
def has_mx(domain: str, timeout: float = 2.5) -> bool:
    """Return True if MX records exist for the domain."""
    if not domain:
        return False
    try:
        answers = resolver.resolve(domain, 'MX', lifetime=timeout)
        return len(answers) > 0
    except (resolver.NoAnswer, resolver.NXDOMAIN, resolver.Timeout, exception.DNSException):
        return False

def is_free_mailbox(domain: str) -> bool:
    return domain in FREE_MAILBOX_DOMAINS

def is_disposable(domain: str) -> bool:
    return domain in DISPOSABLE_DOMAINS or domain.endswith(".mailinator.com")

def is_role_local(local: str) -> bool:
    token = local.split("+")[0].split(".")[0]
    return token in ROLE_LOCALPARTS

def email_status(email: str) -> str:
    """
    Label email for the UI:
      - Valid: passes format+MX and not disposable/role/free
      - Risky: role OR free OR disposable
      - Unknown: everything else
    """
    local, domain = split_email(email)
    fmt_ok = is_valid_format(email)
    mx_ok = has_mx(domain) if fmt_ok else False
    disposable = is_disposable(domain)
    role = is_role_local(local)
    free = is_free_mailbox(domain)

    if fmt_ok and mx_ok and not disposable and not role and not free:
        return "Valid"
    if role or free or disposable:
        return "Risky"
    return "Unknown"
