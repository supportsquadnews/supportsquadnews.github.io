import hashlib
import html
import json
import re
import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from defusedxml import ElementTree
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "public/news.json"
FEEDS = json.loads((ROOT / "config/feeds.json").read_text("utf8"))
SCHEMA = Draft202012Validator(
    json.loads((ROOT / "config/news.schema.json").read_text("utf8"))
)
WEEK = timedelta(days=7)
TOPICS = {
    "hardware": r"gpu\w*|webgpu|direct3d|motherboard\w*|processors?|chipsets?|hardware|ssd|ryzen|geforce|radeon|intel|nvidia|amd|graphics cards?|laptops?|pc builds?|raspberry pi|rack of servers",
    "data": r"data science|data insights|datasets?|analytics|statistics|data analysis|data visuali[sz]ation|charts|data engineering|pandas|data on|data pipelines?",
    "security": r"cyber\w*|ransomware|malware|encrypt\w*|security|privacy|phishing|malicious|data breach\w*|surveillance|vulnerabilit\w*|fido2|spyware|passkeys?|certificate authority",
    "ai": r"ai|llms?|generative|artificial intelligence|machine learning|neural networks?|chatgpt|deep learning|gemini|copilot|ollama|agentic|coding agents?",
    "tech": r"gam(?:e|es|ing|ers?)|playstation|xbox|nintendo|steam|android|iphone|windows 11|linux mint|desktop|smartphone\w*|virtualbox|ubuntu|usb stick",
    "dev": r"python|rust|javascript|typescript|git\w*|developers?|api\w*|sdk|code|coding|debug\w*|kubernetes|programming|web platform|markdown|css|software development|devtools|compiler\w*",
}
NOISE = re.compile(
    r"\b(sponsored|holiday|giveaway|discount|coupon|deals?|hiring|fundraiser|weekly roundup|drama alert|webinar|donate|advertisement)\b",
    re.IGNORECASE,
)
UNSAFE = re.compile(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069<>]")


def stamp(dt):
    return dt.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_date(value):
    if not value:
        raise ValueError("Missing date")
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        dt = parsedate_to_datetime(value)
    if dt.tzinfo is None:
        raise ValueError("Missing timezone")
    return dt.astimezone(UTC)


def check(ok):
    if not ok:
        raise ValueError("Invalid record or invariant")


def safe_url(url, host):
    check(url and not re.search(r'[\s\\<>"\x00-\x1f\x7f]', url) and len(url) <= 600)
    parts = urlsplit(url)
    check(
        parts.scheme == "https"
        and parts.netloc == host
        and parts.path.startswith("/")
        and len(parts.path) > 1
    )
    return url


def identity(url):
    p = urlsplit(url)
    query = sorted(
        (k, v)
        for k, v in parse_qsl(p.query, keep_blank_values=True)
        if not k.lower().startswith("utm_") and k not in ("fbclid", "gclid")
    )
    key = p._replace(
        fragment="", path=p.path.rstrip("/"), query=urlencode(query)
    ).geturl()
    return hashlib.sha256(key.encode()).hexdigest()[:24]


class TextOnly(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hide = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "iframe", "svg", "noscript"):
            self.hide += 1
        if tag in ("br", "p", "div", "h1", "h2", "li"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("style", "script", "iframe", "svg", "noscript"):
            self.hide = max(0, self.hide - 1)

    def handle_data(self, data):
        if not self.hide:
            self.parts.append(data)


def clean(s):
    parser = TextOnly()
    parser.feed(html.unescape(s[:12000]))
    parser.close()
    return " ".join(UNSAFE.sub(" ", "".join(parser.parts)).split())


def summary(s):
    s = re.split(
        r"(?i)\s+(?:the post .+ appeared first|read more\b|continue reading|view article|read the full)",
        clean(s),
        maxsplit=1,
    )[0]
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", s)
    first = sentences[0]
    if len(first) < 100 and len(sentences) > 1 and len(first) + len(sentences[1]) < 215:
        first += " " + sentences[1]
    return first if len(first) <= 230 else first[:226].rsplit(" ", 1)[0] + "…"


def classify(title, desc, fallback):
    for text in [title, desc]:
        for cat, pattern in TOPICS.items():
            if re.search(r"\b(?:" + pattern + r")\b", text, re.IGNORECASE):
                return cat
    return fallback


# Collapse common paraphrases, inflections and word-order changes without a second model.
ALIASES = {
    word: group[0]
    for group in (
        [
            "release",
            "releases",
            "launch",
            "launches",
            "unveil",
            "unveils",
            "introduces",
            "rolls",
            "ships",
            "debuts",
            "announces",
            "released",
            "launched",
        ],
        ["patch", "patches", "fixes", "fix", "resolves", "addresses"],
        ["vulnerability", "flaw", "vulnerabilities", "bug", "bugs", "flaws"],
        ["gpu", "gpus", "graphics"],
        ["ai", "artificial", "intelligence"],
    )
    for word in group
}


def concepts(title):
    return {
        ALIASES.get(t, t)
        for t in re.findall(r"[a-z0-9]+(?:\.[0-9]+)*", title.lower())
        if t
        not in [
            "version",
            "a",
            "the",
            "to",
            "on",
            "for",
            "in",
            "an",
            "how",
            "and",
            "is",
            "of",
            "at",
            "its",
            "out",
            "new",
            "with",
            "from",
            "you",
            "your",
            "this",
            "by",
            "it",
            "now",
            "latest",
        ]
    }


def similar(a, b):
    a, b = concepts(a), concepts(b)
    numbers = lambda s: {x for x in s if x[0].isdigit()}
    if numbers(a) and numbers(b) and numbers(a) != numbers(b):
        return False
    return a == b or (len(a & b) >= 3 and len(a & b) / len(a | b) >= 0.62)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(feed):
    url = safe_url(feed["url"], feed["host"])
    for attempt in range(2):
        try:
            req = Request(
                url, headers={"User-Agent": "SupportSquadNews/1.0 RSS Reader"}
            )
            with build_opener(NoRedirect).open(req, timeout=12) as response:
                data = response.read(3_000_001)
            check(len(data) <= 3_000_000)
            return data
        except OSError:
            if attempt:
                raise
            time.sleep(1)


def records(raw, feed, now):
    root = ElementTree.fromstring(raw, forbid_dtd=True)
    items = root.findall("./channel/item") or root.findall("{*}entry")
    check(items)
    for item in items[:100]:
        try:

            def field(name, item=item):
                return (item.findtext("{*}" + name) or "").strip()

            dt = parse_date(field("pubDate") or field("published"))
            if not now - WEEK < dt <= now:
                continue
            url = safe_url(
                field("link") or item.find("{*}link").get("href"), feed["host"]
            )
            title = clean(field("title"))
            desc = summary(field("description") or field("summary"))
            if re.match(r"^(I say|That is|It is because|This is why)", desc) and field(
                "encoded"
            ):
                desc = summary(field("encoded"))
            if len(desc) > 200 and ": " in desc and len(desc.split(": ")[0]) > 95:
                desc = desc.split(": ")[0] + "."
            desc = re.sub("^Editors: .+? (?=Similar to previous releases)", "", desc)
            if (
                not 12 <= len(title) <= 190
                or len(desc) < 32
                or NOISE.search(title + " " + desc)
                or desc == title
            ):
                continue
            cat = classify(title, desc, feed["fallback"])
            if not cat:
                continue
            if re.search(
                r"all rights reserved|no redistribution|cc by-nd", desc, re.IGNORECASE
            ):
                continue
            author = clean(
                ", ".join(n.text for n in item.findall("{*}creator") if n.text)
                or field("author/{*}name")
            )[:140]
            score = (
                feed["authority"] * 5
                - 5 * int(desc.endswith("…"))
                + int(len(desc) >= 70) * 5
                + int(bool(classify(title, "", None))) * 8
            )
            yield {
                "id": identity(url),
                "title_en": title,
                "summary_en": desc,
                "source_url": url,
                "category": cat,
                "source": feed["name"],
                "author": author,
                "license": feed["license"],
                "published_at": stamp(dt),
                "expires_at": stamp(dt + WEEK),
                "collected_at": stamp(now),
                "relevance_score": score,
                "image_url": "topics.webp",
            }
        except (ValueError, TypeError, IndexError, AttributeError, OverflowError):
            continue


def duplicate(a, b):
    if a["id"] == b["id"] or similar(a["title_en"], b["title_en"]):
        return True
    if a["source"] != b["source"] or a["category"] != b["category"]:
        return False

    def products(row):
        text = row["title_en"] + ". " + row["summary_en"]
        return set(
            re.findall(r"\b[A-Z][a-z]+(?: (?:the |of )?[A-Z][a-z]+){1,3}\b", text)
        )

    return bool(products(a) & products(b)) and abs(
        parse_date(a["published_at"]) - parse_date(b["published_at"])
    ) < timedelta(hours=4)


def validate(data, now, active=True):
    SCHEMA.validate(data)
    rows = data["articles"]
    check(not rows or data["updated_at"])
    if data["updated_at"]:
        updated = parse_date(data["updated_at"])
        check(updated <= now and stamp(updated) == data["updated_at"])
    check(all(n <= 5 for n in Counter(x["category"] for x in rows).values()))
    check(len({x["id"] for x in rows}) == len(rows))
    for i, row in enumerate(rows):
        feed = next((f for f in FEEDS if f["name"] == row["source"]), None)
        check(feed and feed["license"] == row["license"])
        check(row["id"] == identity(safe_url(row["source_url"], feed["host"])))
        check(all(not UNSAFE.search(v) for v in row.values() if isinstance(v, str)))
        check(not any(duplicate(row, x) for x in rows[:i]))
        pub, col, end = [
            parse_date(row[k]) for k in ("published_at", "collected_at", "expires_at")
        ]
        check(
            [stamp(pub), stamp(col), stamp(end)]
            == [row["published_at"], row["collected_at"], row["expires_at"]]
        )
        check(pub <= col <= updated and end == pub + WEEK and col < end)
        if active:
            check(now < end)
