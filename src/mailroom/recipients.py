"""Who may be on our list, and who may receive practice mail. The one copy of these rules."""

SUBSCRIBER_DOMAIN = "example.com"
PRACTICE_DOMAINS: tuple[str, ...] = ("example.com", "resend.dev")


def bare_address(text: str) -> str:
    """The address itself: "Ayesha Khan <ayesha.khan@example.com>" gives ayesha.khan@example.com."""
    text = text.strip()
    if text.endswith(">") and "<" in text:
        return text[text.rindex("<") + 1 : -1].strip()
    return text


def domain_of(email: str) -> str:
    """The part after the @, in lower case."""
    return email.rsplit("@", 1)[-1].strip().lower()


def subscriber_address_problem(email: str) -> str | None:
    """Our own rule for the list: every subscriber is at @example.com."""
    if domain_of(email) == SUBSCRIBER_DOMAIN:
        return None
    return f"{email} is not at @{SUBSCRIBER_DOMAIN}"


def recipient_problem(email: str) -> str | None:
    """Practice mail goes only to @example.com and @resend.dev. None means the address is fine.

    A named address, "Name <address>", is judged by the address inside the brackets.
    """
    address = bare_address(email)
    if "@" in address and domain_of(address) in PRACTICE_DOMAINS:
        return None
    allowed = " and ".join(f"@{domain}" for domain in PRACTICE_DOMAINS)
    return f"{email} is not a practice address: only {allowed} may receive mail"
