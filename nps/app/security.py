import hashlib
import re
from collections.abc import Iterable
from urllib.parse import urlsplit, urlunsplit

ORIGIN_RE = re.compile(r"^https?://[A-Za-z0-9.-]+(:\d{1,5})?$")


def hash_ip(ip: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{ip}".encode()).hexdigest()


def strip_query(url: str | None) -> str | None:
    """Keep scheme, host and path only; drop query strings and fragments (they can hold PII)."""
    if not url:
        return None
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return None
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def is_valid_origin(origin: str) -> bool:
    return bool(ORIGIN_RE.match(origin))


def frame_ancestors(origins: Iterable[str]) -> str:
    """CSP frame-ancestors for the widget iframe.

    Browsers check every ancestor, so 'self' is always included: it lets the admin demo
    console (on this origin) frame a host site that in turn frames the widget.
    """
    valid = [o for o in origins if is_valid_origin(o)]
    return " ".join(["'self'", *valid])
