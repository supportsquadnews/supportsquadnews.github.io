import argparse
import json
import os
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from .core import (
    DATA,
    FEEDS,
    WEEK,
    clean,
    duplicate,
    fetch,
    parse_date,
    records,
    stamp,
    validate,
)
from .translate import Translator


def atomic(path, data):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, delete=False, mode="w", encoding="utf8", suffix=".tmp"
        ) as out:
            temp = out.name
            json.dump(data, out, ensure_ascii=False, indent=2)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
    finally:
        if temp and os.path.exists(temp):
            os.unlink(temp)


def collect(now, get=fetch):
    def one(feed):
        if not feed.get("enabled", True):
            return []
        try:
            rows = list(records(get(feed), feed, now))
            print(feed["name"], len(rows), "eligible")
            return rows
        except Exception as e:  # noqa: BLE001 - isolate each untrusted feed
            print("Feed skipped:", feed["name"], type(e).__name__)
            return []

    with ThreadPoolExecutor(max_workers=4) as pool:
        return [row for group in pool.map(one, FEEDS) for row in group]


def rank(row, now):
    return row["relevance_score"] + 37 * (parse_date(row["expires_at"]) - now) / WEEK


def select(previous, candidates, now, translate):
    validate(previous, now, active=False)
    enabled = {f["name"] for f in FEEDS if f.get("enabled", True)}
    old = {
        r["id"]: r.copy()
        for r in previous["articles"]
        if parse_date(r["expires_at"]) > now and r["source"] in enabled
    }
    choices = list(old.values())
    for r in candidates:
        prior = old.get(r["id"])
        if prior:
            if all(
                prior[k] == r[k]
                for k in ("title_en", "summary_en", "published_at", "category")
            ):
                prior.update(
                    author=r["author"] or prior["author"],
                    relevance_score=r["relevance_score"],
                )
                continue
            # Prefer corrected copy, retaining the earlier record as fallback.
            if prior["published_at"] != r["published_at"]:
                continue
        choices.append(r)
    chosen = []
    counts = Counter()
    for r in sorted(
        choices,
        key=lambda a: (rank(a, now), "title_ar" not in a, a["published_at"], a["id"]),
        reverse=True,
    ):
        cat = r["category"]
        if counts[cat] >= 5 or any(duplicate(r, o) for o in chosen):
            continue
        if "title_ar" not in r:
            try:
                r = dict(
                    r,
                    title_ar=clean(translate(r["title_en"])),
                    summary_ar=clean(translate(r["summary_en"])),
                    translation="machine",
                )
                validate({"updated_at": stamp(now), "articles": [r]}, now)
            except Exception as exc:  # noqa: BLE001 - isolate native inference errors
                print("Translation skipped:", r["id"], type(exc).__name__)
                continue
        chosen.append(r)
        counts[cat] += 1
    chosen.sort(key=lambda x: (x["published_at"], x["id"]), reverse=True)
    if chosen == previous["articles"]:
        return previous
    return {"updated_at": stamp(now), "articles": chosen}


def update(
    path=DATA, clock=lambda: datetime.now(UTC), get=fetch, translate=None, prune=False
):
    previous = json.loads(path.read_text("utf8"))
    now = clock()
    validate(previous, now, active=False)
    result = select(
        previous, [] if prune else collect(now, get), now, translate or Translator()
    )
    end = clock()
    result = select(result, [], end, None)
    validate(result, end)
    if previous != result:
        atomic(path, result)
        print("Updated", len(result["articles"]), "articles")
    else:
        print("Unchanged", len(result["articles"]), "articles")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=["refresh", "validate", "prune"], default="refresh", nargs="?"
    )
    action = parser.parse_args().action
    if action == "validate":
        validate(json.loads(DATA.read_text("utf8")), datetime.now(UTC))
    else:
        update(prune=action == "prune")
