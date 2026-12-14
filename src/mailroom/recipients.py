"""Who may be on our list, and who may receive practice mail. The one copy of these rules."""

SUBSCRIBER_DOMAIN = "example.com"
PRACTICE_DOMAINS: tuple[str, ...] = ("example.com", "resend.dev")


def domain_of(email: str) -> str:
    """The part after the @, in lower case."""
    return email.rsplit("@", 1)[-1].strip().lower()


def subscriber_address_problem(email: str) -> str | None:
    """Our own rule for the list: every subscriber is at @example.com."""
    if domain_of(email) == SUBSCRIBER_DOMAIN:
        return None
    return f"{email} is not at @{SUBSCRIBER_DOMAIN}"


def recipient_problem(email: str) -> str | None:
    """Practice mail goes only to @example.com and @resend.dev. None means the address is fine."""
    if "@" in email and domain_of(email) in PRACTICE_DOMAINS:
        return None
    allowed = " and ".join(f"@{domain}" for domain in PRACTICE_DOMAINS)
    return f"{email} is not a practice address: only {allowed} may receive mail"
