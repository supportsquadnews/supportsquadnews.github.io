"""Reserve the daily slot durably before any network delivery."""

import json
import os
import re
import subprocess
from datetime import UTC, datetime, timedelta, timezone
from urllib.request import Request, build_opener

from .core import DATA, ROOT, NoRedirect, parse_date, validate
from .news import atomic, rank

STATE = ROOT / ".github/digest.json"
RIYADH = timezone(timedelta(hours=3), "Asia/Riyadh")
CATEGORIES = {
    "hardware": "Hardware • الأجهزة",
    "security": "Cybersecurity • الأمن السيبراني",
    "data": "Data Science • علم البيانات",
    "tech": "Gaming & Tech • الألعاب والتقنية",
    "dev": "Programming • البرمجة",
    "ai": "AI • الذكاء الاصطناعي",
}


def plan(rows, previous, now, hour):
    local = now.astimezone(RIYADH)
    day = local.date().isoformat()
    if not 0 <= hour <= 23:
        raise ValueError("Invalid digest hour")
    if local.hour < hour or previous.get("day", "") >= day:
        return None
    active = [
        r
        for r in rows
        if parse_date(r["published_at"]) <= now < parse_date(r["expires_at"])
    ]
    seen = set(previous.get("ids", [])) & {r["id"] for r in active}
    picks = {}
    for r in sorted(active, key=lambda r: rank(r, now), reverse=True):
        if r["id"] not in seen:
            picks.setdefault(r["category"], r)
    if not picks:
        return None
    return list(picks.values()), {
        "day": day,
        "ids": sorted(seen | {r["id"] for r in picks.values()}),
    }


def safe(text):
    return re.sub(
        r"([\\*_~\x60|<>\[\]()@])", r"\\\1", re.sub(r"https?://\S+", "", text)
    )


def payload(picks, site):
    fields = []
    for r in picks:
        credit = safe(r["author"] or r["source"])
        if r["source"] == "Fedora Magazine":
            credit = "By " + credit + " from Fedora Magazine"
        elif r["author"]:
            credit += " · " + safe(r["source"])
        url = r["source_url"].replace("(", "%28").replace(")", "%29")
        license = r["license"]
        value = f"[{safe(r['title_en'])}]({url})\n{safe(r['title_ar'])}\n{credit} · [CC {license.upper()} 4.0](https://creativecommons.org/licenses/{license}/4.0/)"
        if len(value) <= 890:
            fields.append({"name": CATEGORIES[r["category"]], "value": value})
    if len(fields) != len(picks):
        raise ValueError("Invalid message size")
    return {
        "username": "Support Squad News",
        "avatar_url": site + "/dark.png",
        "allowed_mentions": {"parse": []},
        "embeds": [
            {
                "title": "Support Squad News • موجز اليوم",
                "url": site + "/",
                "color": 0xFB2143,
                "description": "[Read the news • تصفّح الأخبار]("
                + site
                + "/)\nترجمات غير رسمية من سبورت سكواد بمساعدة الترجمة الآلية، ولا تمثل الناشرين أو المؤلفين.",
                "fields": fields,
                "footer": {"text": "Your PC Crew, Always on Duty"},
            }
        ],
    }


def post(url, body):
    request = Request(
        url + "?wait=true",
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "SupportSquadNews/1.0",
        },
    )
    try:
        with build_opener(NoRedirect).open(request, timeout=15) as response:
            if not 200 <= response.status < 300:
                raise OSError()
    except Exception:  # noqa: BLE001 - never expose webhook request details
        raise SystemExit(
            "Discord delivery unconfirmed. Inspect channel before any manual retry."
        ) from None


def reserve(state):
    atomic(STATE, state)
    for args in (
        ["add", ".github/digest.json"],
        ["commit", "-m", "Reserve daily digest [skip ci]"],
        ["push", "origin", "HEAD:main"],
    ):
        subprocess.run(["git", *args], cwd=ROOT, check=True)


def deliver(env, rows, previous, now, save=reserve, send=post):
    if (
        env.get("GITHUB_ACTIONS") != "true"
        or env.get("DISCORD_ENABLED") != "true"
        or env.get("GITHUB_REF") != "refs/heads/main"
    ):
        return False
    hook = env.get("DISCORD_WEBHOOK_URL", "")
    if not hook:
        return False
    if not re.fullmatch(r"https://discord\.com/api/webhooks/\d+/[A-Za-z0-9_.-]+", hook):
        raise SystemExit("Invalid webhook configuration")
    site = env.get("SITE_URL", "").rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?:/[\w.-]+)*", site):
        raise SystemExit("Invalid site URL")
    result = plan(rows, previous, now, int(env.get("DIGEST_HOUR") or "18"))
    if not result:
        return False
    picks, state = result
    body = payload(picks, site)
    save(state)
    send(hook, body)
    return True


if __name__ == "__main__":
    data = json.loads(DATA.read_text("utf8"))
    now = datetime.now(UTC)
    validate(data, now, active=False)
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    print(
        "Sent"
        if deliver(os.environ, data["articles"], state, now)
        else "No delivery due"
    )
