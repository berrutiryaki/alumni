"""
Logo.dev CDN Helper — resolves company logos from company names or domains.

Environment variable:
  - LOGO_DEV_PUBLISHABLE_KEY (publishable token from https://logo.dev)

No database changes or network calls happen on the backend; URLs are rendered
directly into HTML <img> tags with lazy loading and onerror monogram fallback.
"""

import os
import re
from urllib.parse import quote

LOGO_DEV_PUBLISHABLE_KEY = os.getenv("LOGO_DEV_PUBLISHABLE_KEY", "").strip()

# Curated Turkish & global company -> canonical domain mapping
COMPANY_DOMAINS: dict[str, str] = {
    "trendyol": "trendyol.com",
    "getir": "getir.com",
    "hepsiburada": "hepsiburada.com",
    "insider": "useinsider.com",
    "peak": "peak.com",
    "peak games": "peak.com",
    "yemeksepeti": "yemeksepeti.com",
    "turkcell": "turkcell.com.tr",
    "garanti": "garantibbva.com.tr",
    "garanti bbva": "garantibbva.com.tr",
    "thy": "turkishairlines.com",
    "turk hava yollari": "turkishairlines.com",
    "türk hava yolları": "turkishairlines.com",
    "turkish airlines": "turkishairlines.com",
    "siemens": "siemens.com",
    "aselsan": "aselsan.com.tr",
    "havelsan": "havelsan.com.tr",
    "roketsan": "roketsan.com.tr",
    "tusas": "tusas.com",
    "tusaş": "tusas.com",
    "baykar": "baykartech.com",
    "microsoft": "microsoft.com",
    "google": "google.com",
    "amazon": "amazon.com",
    "meta": "meta.com",
    "apple": "apple.com",
    "netflix": "netflix.com",
    "spotify": "spotify.com",
    "uber": "uber.com",
    "stripe": "stripe.com",
    "github": "github.com",
    "openai": "openai.com",
    "nvidia": "nvidia.com",
    "intel": "intel.com",
    "ibm": "ibm.com",
    "oracle": "oracle.com",
    "sap": "sap.com",
    "vodafone": "vodafone.com.tr",
    "turk telekom": "turktelekom.com.tr",
    "türk telekom": "turktelekom.com.tr",
    "akbank": "akbank.com",
    "is bankasi": "isbank.com.tr",
    "iş bankası": "isbank.com.tr",
    "yapi kredi": "yapikredi.com.tr",
    "yapı kredi": "yapikredi.com.tr",
    "sahibinden": "sahibinden.com",
    "n11": "n11.com",
    "dream games": "dreamgames.com",
    "papara": "papara.com",
    "iyzico": "iyzico.com",
    "migros": "migros.com.tr",
    "arcelik": "arcelikglobal.com",
    "arçelik": "arcelikglobal.com",
    "vestel": "vestel.com.tr",
    "ford otosan": "fordotosan.com.tr",
    "koc holding": "koc.com.tr",
    "koç holding": "koc.com.tr",
    "sabanci": "sabanci.com",
    "sabancı": "sabanci.com",
}

_TR_FOLD = str.maketrans({
    "ç": "c",
    "ğ": "g",
    "ı": "i",
    "i": "i",
    "ö": "o",
    "ş": "s",
    "ü": "u",
    "İ": "i",
})

_DOMAIN_RE = re.compile(
    r"(?:https?://)?(?:www\.)?([a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*\.[a-z]{2,})\b",
    re.IGNORECASE,
)

# Longest keys first so multi-word company names match before single words
_SORTED_DOMAIN_KEYS = sorted(COMPANY_DOMAINS.keys(), key=len, reverse=True)


def _normalize_turkish(text: str) -> str:
    return text.replace("İ", "i").replace("I", "i").lower().translate(_TR_FOLD).strip()


def _extract_direct_domain(text: str) -> str | None:
    """Return a clean domain if the input directly contains one (e.g. 'stripe.com')."""
    match = _DOMAIN_RE.search(text)
    if not match:
        return None
    candidate = match.group(1).lower()
    # Ignore common legal abbreviations like 'a.s.' or 'ltd.sti'
    if candidate in ("a.s", "a.ş", "ltd.sti", "tic.a"):
        return None
    # Require a plausible TLD (at least 2 chars) and non-single-letter root unless known
    parts = candidate.split(".")
    if len(parts) < 2 or len(parts[-1]) < 2:
        return None
    if len(parts) == 2 and len(parts[0]) == 1:
        return None
    return candidate


def company_logo_url(company_name: str | None) -> str | None:
    """
    Build a Logo.dev CDN image URL for the given company name.
    Returns None if LOGO_DEV_PUBLISHABLE_KEY or company_name is empty.
    """
    key = os.getenv("LOGO_DEV_PUBLISHABLE_KEY", "").strip()
    if not key or not company_name:
        return None

    raw = str(company_name).strip()
    if not raw:
        return None

    encoded_key = quote(key, safe="")

    # 1. Direct domain in company name (e.g. 'stripe.com', 'https://stripe.com')
    direct_domain = _extract_direct_domain(raw)
    if direct_domain:
        return f"https://img.logo.dev/{direct_domain}?token={encoded_key}&size=128&format=png"

    # 2. Curated dictionary lookup (exact match or whole-word match, Turkish-safe)
    lowered = raw.lower()
    folded = _normalize_turkish(raw)

    if lowered in COMPANY_DOMAINS:
        domain = COMPANY_DOMAINS[lowered]
        return f"https://img.logo.dev/{domain}?token={encoded_key}&size=128&format=png"

    if folded in COMPANY_DOMAINS:
        domain = COMPANY_DOMAINS[folded]
        return f"https://img.logo.dev/{domain}?token={encoded_key}&size=128&format=png"

    for alias in _SORTED_DOMAIN_KEYS:
        alias_folded = _normalize_turkish(alias)
        if re.search(rf"(?<![a-z0-9]){re.escape(alias_folded)}(?![a-z0-9])", folded):
            domain = COMPANY_DOMAINS[alias]
            return f"https://img.logo.dev/{domain}?token={encoded_key}&size=128&format=png"

    # 3. Fallback to Logo.dev company-name search endpoint
    encoded_name = quote(raw, safe="")
    return f"https://img.logo.dev/name/{encoded_name}?token={encoded_key}&size=128&format=png"
