"""Deterministic URL checks (layer 1): no API calls, same answer every time.

Flags links that scam messages in Taiwan commonly use: URL shorteners, look-alike
bank / government / shop domains, odd top-level domains, raw IP addresses and
punycode hosts.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

# Bare domains such as "ctbc-bank.top/login" are matched too, because scam
# messages often drop the "https://" so the link looks shorter.
_TLD = r"(?:com|net|org|tw|cc|top|xyz|icu|vip|shop|live|click|work|buzz|rest|cfd|sbs|info|io|me|co|app|site|online|link|ly|gd|id)"
URL_RE = re.compile(
    rf"(?:https?://[^\s<>\"'，。！？、）)\u3000-\u9fff\uff00-\uffef]+)"
    rf"|(?:www\.[^\s<>\"'，。！？、）)\u3000-\u9fff\uff00-\uffef]+)"
    rf"|(?:\b[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.{_TLD}(?:/[^\s<>\"'，。！？、）)\u3000-\u9fff\uff00-\uffef]*)?)",
    re.IGNORECASE,
)

SHORTENERS = {
    "bit.ly", "reurl.cc", "tinyurl.com", "lihi.cc", "lihi1.cc", "lihi2.cc", "pse.is",
    "t.ly", "is.gd", "goo.gl", "ppt.cc", "s.id", "cutt.ly", "rb.gy", "shorturl.at",
    "t.co", "ow.ly", "x.gd",
}

SUSPICIOUS_TLDS = {
    "top", "xyz", "icu", "vip", "shop", "live", "click", "work", "buzz", "rest",
    "cfd", "sbs", "online", "site", "link", "cc",
}

# Two-level public suffixes used in Taiwan, so "post.gov.tw" -> registrable "post.gov.tw".
_TW_SECOND_LEVEL = {"com.tw", "gov.tw", "org.tw", "edu.tw", "net.tw", "idv.tw"}

# Registrable domains we treat as genuine. Kept short on purpose: an unknown
# domain is not "bad", but an unknown domain that *names* a brand is.
OFFICIAL_DOMAINS = {
    "ctbcbank.com", "cathaybk.com.tw", "esunbank.com", "esunbank.com.tw", "fubon.com",
    "taishinbank.com.tw", "megabank.com.tw", "landbank.com.tw", "bot.com.tw",
    "firstbank.com.tw", "post.gov.tw", "shopee.tw", "momoshop.com.tw", "pchome.com.tw",
    "line.me", "apple.com", "google.com", "7-11.com.tw", "family.com.tw",
    "nhi.gov.tw", "etax.nat.gov.tw", "npa.gov.tw", "165.npa.gov.tw", "gov.tw",
}

# Words that make a host *claim* to be a bank, the government or a big shop.
BRAND_WORDS = {
    "ctbc": "中國信託", "cathay": "國泰", "esun": "玉山", "fubon": "富邦", "taishin": "台新",
    "mega": "兆豐", "landbank": "土地銀行", "firstbank": "第一銀行", "post": "中華郵政",
    "gov": "政府機關", "nhi": "健保署", "etax": "財政部", "165": "165 反詐騙",
    "shopee": "蝦皮", "momo": "momo", "pchome": "PChome", "line": "LINE", "apple": "Apple",
    "7-11": "7-ELEVEN", "family": "全家", "bank": "銀行",
}
DISTINCTIVE_BRANDS = {
    "ctbc", "cathay", "esun", "fubon", "taishin", "landbank", "firstbank", "shopee",
    "pchome", "etax", "momo", "apple", "7-11",
}


@dataclass
class UrlFinding:
    url: str
    host: str
    flags: list[str] = field(default_factory=list)  # machine codes, e.g. "shortener"
    reasons: list[str] = field(default_factory=list)  # plain Chinese for the UI / voice
    score: int = 0  # 0-100


def extract_urls(text: str) -> list[str]:
    seen: list[str] = []
    for m in URL_RE.finditer(text or ""):
        url = m.group(0).rstrip(".,;:")
        if url.lower() not in (s.lower() for s in seen):
            seen.append(url)
    return seen


def registrable_domain(host: str) -> str:
    parts = host.lower().strip(".").split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in _TW_SECOND_LEVEL:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else host.lower()


def _is_official(host: str) -> bool:
    host = host.lower()
    if host.endswith(".gov.tw") or host == "gov.tw":
        return True
    reg = registrable_domain(host)
    return reg in OFFICIAL_DOMAINS or host in OFFICIAL_DOMAINS


def check_url(url: str) -> UrlFinding:
    raw = url if re.match(r"https?://", url, re.I) else "http://" + url
    parts = urlsplit(raw)
    host = (parts.hostname or "").lower()
    f = UrlFinding(url=url, host=host)

    def add(flag: str, reason: str, pts: int) -> None:
        f.flags.append(flag)
        f.reasons.append(reason)
        f.score += pts

    if not host:
        return f

    official = _is_official(host)
    tld = host.rsplit(".", 1)[-1]

    try:
        ipaddress.ip_address(host)
        add("ip_host", "網址是一串數字（IP），正規機構不會這樣給連結", 60)
    except ValueError:
        pass

    if host in SHORTENERS or registrable_domain(host) in SHORTENERS:
        add("shortener", "這是短網址，看不出真正會連到哪裡", 35)

    if "xn--" in host:
        add("punycode", "網址用了特殊編碼字元，可能是外觀相似的假網址", 50)

    if tld in SUSPICIOUS_TLDS and not official:
        add("suspicious_tld", f"網址結尾 .{tld} 常被詐騙網站使用", 30)

    if not official:
        label = host.replace(".", " ").replace("-", " ")
        for word, brand in BRAND_WORDS.items():
            # Distinctive brand names count anywhere in the host ("ctbcbank-verify");
            # generic words ("line", "post", "bank") only as a whole token, so
            # "online-store.com" is not taken for LINE.
            whole_token = re.search(rf"(^| ){re.escape(word)}( |$)", label)
            if whole_token or (word in DISTINCTIVE_BRANDS and word in host):
                add("brand_impersonation", f"網址裝成「{brand}」，但不是官方網域", 55)
                break

    if "gov" in host and not host.endswith(".gov.tw"):
        if "brand_impersonation" not in f.flags:
            add("gov_lookalike", "網址含有 gov，但政府網站一定是 .gov.tw 結尾", 55)

    if "@" in (parts.netloc or ""):
        add("at_sign", "網址中有 @ 符號，真正的目的地被藏起來", 40)

    if host.count("-") >= 2 and not official:
        add("many_hyphens", "網址有很多連字號，常見於仿冒網站", 15)

    if official and not f.flags:
        f.reasons.append("這是官方網域")

    f.score = min(f.score, 100)
    return f
