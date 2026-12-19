import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

from jsonschema import ValidationError

from pipeline.core import (
    FEEDS,
    TOPICS,
    WEEK,
    clean,
    duplicate,
    identity,
    parse_date,
    records,
    safe_url,
    similar,
    stamp,
    validate,
)
from pipeline.digest import RIYADH, deliver, payload, plan
from pipeline.news import atomic, select, update

NOW = datetime(2026, 1, 10, 15, tzinfo=UTC)
EMPTY = {"updated_at": None, "articles": []}


def sample(n=0, cat="dev", age=1):
    url = f"https://kubernetes.io/blog/test-{cat}-{n}"
    return {
        "id": identity(url),
        "category": cat,
        "source": "Kubernetes",
        "author": "",
        "source_url": url,
        "license": "by",
        "image_url": "topics.webp",
        "title_en": f"Test release {cat} version {n}",
        "summary_en": "Synthetic test fixture for pipeline validation.",
        "title_ar": "عنوان تجريبي",
        "summary_ar": "ملخص تجريبي",
        "published_at": stamp(NOW - timedelta(days=age)),
        "expires_at": stamp(NOW - timedelta(days=age) + WEEK),
        "collected_at": stamp(NOW - timedelta(hours=2)),
        "relevance_score": 50 + n,
        "translation": "machine",
    }


def data(*rows):
    return {"updated_at": stamp(NOW), "articles": list(rows)}


def rss(date):
    return f"<rss><channel><item><title>Programming release in Python</title><description>A synthetic fixture used for testing dates.</description><link>https://kubernetes.io/blog/date</link><pubDate>{date}</pubDate></item></channel></rss>".encode()


class Pipeline(unittest.TestCase):
    def test_capacity_and_best_five(self):
        rows = [sample(i, c) for c in TOPICS for i in range(8)]
        result = select(EMPTY, rows, NOW, None)
        validate(result, NOW)
        self.assertEqual(len(result["articles"]), 30)
        for c in TOPICS:
            self.assertEqual(
                sorted(
                    r["relevance_score"]
                    for r in result["articles"]
                    if r["category"] == c
                ),
                list(range(53, 58)),
            )
        with self.assertRaises(ValidationError):
            validate(data(*rows), NOW)
        with self.assertRaises(ValueError):
            validate(data(*rows[:6]), NOW)

    def test_dates(self):
        for s in (
            "",
            "not a date",
            "2026-02-31",
            "2026-01-11T00:00:00Z",
            "2026-01-01T11:00:00Z",
            "2026-01-09T00:00:00",
        ):
            self.assertFalse(list(records(rss(s), FEEDS[2], NOW)))
        self.assertEqual(
            len(list(records(rss("2026-01-09T14:00:00+03:00"), FEEDS[2], NOW))), 1
        )

    def test_expiry_exactly_seven_days(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "news.json"
            atomic(path, data(sample(age=7), sample(1, age=6)))
            update(path, lambda: NOW, prune=True)
            self.assertEqual(
                json.loads(path.read_text(encoding="utf-8"))["articles"], [sample(1, age=6)]
            )
            with self.assertRaises(ValueError):
                validate(data(sample(age=7)), NOW)
            with self.assertRaises(ValueError):
                validate(data(dict(sample(), expires_at=stamp(NOW + WEEK))), NOW)

    def test_duplicates(self):
        a = sample()
        self.assertEqual(a["id"], identity(a["source_url"] + "/?utm_source=x#label"))
        self.assertTrue(
            similar(
                "Acme launches new AI model",
                "Acme unveils artificial intelligence model",
            )
        )
        self.assertFalse(similar("Acme launches model 1", "Acme launches model 2"))
        self.assertTrue(
            duplicate(
                dict(a, title_en="Example Works update"),
                dict(sample(2), title_en="Research from Example Works"),
            )
        )
        self.assertEqual(len(select(EMPTY, [a, a], NOW, None)["articles"]), 1)

    def test_untrusted(self):
        self.assertEqual(
            clean('<script>alert(1)</script><b>Text</b><img src="x">'), "Text"
        )
        for url in (
            "javascript:alert(1)",
            "https://evil.invalid/a",
            "https://kubernetes.io@evil.invalid/a",
            "https://kubernetes.io\\@evil.invalid/",
            "http://kubernetes.io/a",
        ):
            with self.assertRaises(ValueError):
                safe_url(url, "kubernetes.io")
        with self.assertRaises(ValueError):
            list(records(b"<!DOCTYPE rss><rss/>", FEEDS[2], NOW))

    def test_failures_preserve_and_do_not_rewrite(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "news.json"
            atomic(path, data(sample()))
            before = path.read_bytes()
            with patch("pipeline.news.atomic") as write:
                for get in (
                    Mock(side_effect=TimeoutError),
                    lambda f: b"<broken>",
                    lambda f: rss("2026-01-09T12:00:00Z"),
                ):
                    update(path, lambda: NOW, get, Mock(side_effect=RuntimeError))
                write.assert_not_called()
            with patch("os.replace", side_effect=OSError), self.assertRaises(OSError):
                atomic(path, EMPTY)
            self.assertEqual(path.read_bytes(), before)

    def test_translation_and_reuse(self):
        raw = list(records(rss("2026-01-09T12:00:00Z"), FEEDS[2], NOW))
        fn = Mock(return_value="الترجمة التجريبية")
        result = select(EMPTY, raw, NOW, fn)
        self.assertEqual(len(result["articles"]), 1)
        self.assertEqual(select(result, raw, NOW, fn), result)
        self.assertEqual(fn.call_count, 2)
        self.assertEqual(select(EMPTY, raw, NOW, lambda x: x), EMPTY)

    def test_digest(self):
        rows = [sample(), sample(1), sample(1, "ai")]
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REF": "refs/heads/main",
            "DISCORD_ENABLED": "true",
            "SITE_URL": "https://example.org/news",
            "DISCORD_WEBHOOK_URL": "https://" + "discord.com/api/webhooks/" + "0/test",
        }
        state = {}
        sender = Mock()

        def run(env, now=NOW):
            return deliver(env, rows, state, now, state.update, sender)

        self.assertFalse(run({}))
        self.assertFalse(run(dict(env, DISCORD_ENABLED="false")))
        self.assertFalse(run(dict(env, DISCORD_WEBHOOK_URL="")))
        self.assertFalse(run(env, NOW - timedelta(seconds=1)))
        self.assertTrue(run(env))
        body = sender.call_args.args[1]
        self.assertEqual(body["allowed_mentions"], {"parse": []})
        self.assertEqual(len(body["embeds"]), 1)
        embed = body["embeds"][0]
        self.assertEqual(len(state["ids"]), 1)
        chosen = next(row for row in rows if row["id"] == state["ids"][0])
        self.assertIn("## English", embed["description"])
        self.assertIn("## العربية", embed["description"])
        self.assertIn(chosen["title_en"], embed["description"])
        self.assertIn(chosen["title_ar"], embed["description"])
        self.assertEqual(embed["url"], env["SITE_URL"] + "/")
        self.assertEqual(embed["image"]["url"],
                         f"{env['SITE_URL']}/discord-thumb-{chosen['category']}.jpg")
        self.assertNotIn("thumbnail", embed)
        self.assertNotIn("fields", embed)
        self.assertNotIn("Source details", embed["description"])
        self.assertNotIn("CC BY", embed["description"])
        self.assertEqual(embed["author"]["url"], chosen["source_url"])
        self.assertEqual(embed["footer"]["text"],
                         "Your PC Crew, Always on Duty · " +
                         parse_date(chosen["published_at"]).astimezone(RIYADH).strftime("%d %b %Y"))
        self.assertNotIn("timestamp", embed)
        with self.assertRaises(ValueError):
            payload(rows, env["SITE_URL"])
        self.assertFalse(run(env))
        sender.assert_called_once()
        self.assertEqual(len(plan(rows, state, NOW + timedelta(days=1), 18)[0]), 1)
        state.clear()
        sender.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            run(env)
        self.assertFalse(run(env))
        self.assertFalse(plan([sample(age=7)], {}, NOW, 18))

    def test_digest_field_limits_and_mentions(self):
        row = sample()
        row["title_en"] = "@everyone " + "*" * 215
        row["summary_en"] = "@here " + "_" * 380
        body = payload([row], "https://example.org/news")
        self.assertEqual(body["allowed_mentions"], {"parse": []})
        self.assertLessEqual(len(body["embeds"][0]["description"]), 2048)
        self.assertIn(r"\@everyone", body["embeds"][0]["description"])
