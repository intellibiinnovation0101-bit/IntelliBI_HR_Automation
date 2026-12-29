"""28-Dec-2026: the company name is written "IntelliBI" everywhere a person reads it (never Intellibi, INTELLIBI, Intelli BI).
Only the stand-alone word is changed: e-mail addresses, web addresses and identifiers that merely contain it are left alone."""
import re

_BRAND = re.compile(r"(?<![A-Za-z0-9@./_-])intelli[ -]?bi(?![A-Za-z0-9@._-])", re.I)


def brand_name(text):
    """`text` with every stand-alone spelling of the company name replaced by IntelliBI (anything that is not text is returned as is)."""
    return _BRAND.sub("IntelliBI", text) if isinstance(text, str) and text else text
