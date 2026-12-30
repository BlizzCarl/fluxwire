import os
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import bot
import offline_translate


class ReliabilityTests(unittest.TestCase):
    def setUp(self):
        bot.GEMINI_BLOCK.clear()
        bot.GEMINI_BUSY.clear()
        bot.PROBLEMS.clear()
        self.addCleanup(bot.GEMINI_BLOCK.clear)
        self.addCleanup(bot.GEMINI_BUSY.clear)
        self.addCleanup(bot.PROBLEMS.clear)
        bot.GOOGLE_NEXT_REQUEST = bot.GOOGLE_COOLDOWN = 0

    def test_bad_rss_html_not_counted_as_success(self):
        response = Mock(content=b"<html><body>login page</body></html>")
        with patch.object(bot.requests, "get", return_value=response):
            items, error = bot.fetch_feed({"key": "games"}, {"name": "Example", "url": "https://example.test"})
        self.assertEqual(items, [])
        self.assertTrue(error)

    def test_503_switches_off_model_with_no_retries(self):
        resp = Mock(status_code=503, text="UNAVAILABLE")
        with patch.object(bot.requests, "post", return_value=resp) as request:
            with self.assertRaises(bot.Overloaded):
                bot.gemini("test", {}, model=bot.GEMINI_MODEL)
            self.assertGreater(bot.GEMINI_BUSY[bot.GEMINI_MODEL], time.time())
            with self.assertRaises(bot.Overloaded):
                bot.gemini("test", {}, model=bot.GEMINI_MODEL)
            self.assertEqual(request.call_count, 1)
        self.assertTrue(bot.rating_down())

    def _old_story(self):
        now = time.time()
        return {"category": "movies", "importance": None, "world": None,
                "first_seen": now - 3*3600, "rate_tries": 0, "signals": {},
                "members": [{"source": "Variety", "title": "Harry Potter series premieres today",
                             "summary": "Official premiere", "date": now - 3*3600}]}

    def test_503_old_backlog_fallback_does_not_send_false_alarm(self):
        story = self._old_story()
        resp = Mock(status_code=503, text="UNAVAILABLE")
        with patch.object(bot, "GEMINI_API_KEY", "fake"), patch.object(bot, "RATE_MODELS", ["test"]), \
                patch.object(bot, "QUOTA_FALLBACK", True), patch.object(bot.requests, "post", return_value=resp), \
                patch.object(bot, "BOT_TOKEN", "fake"), patch.object(bot, "ADMIN_CHAT_ID", "test-admin"), \
                patch.object(bot, "tg") as telegram:
            bot.rate_stories([story])
            self.assertTrue(bot.rating_down())
            self.assertTrue(bot.eligible(story, time.time()))
            bot.send_alerts({"alerts": {}})
            telegram.assert_not_called()
            self.assertNotIn("rate", bot.PROBLEMS)

    def test_503_without_fallback_still_alerts(self):
        story = self._old_story()
        resp = Mock(status_code=503, text="UNAVAILABLE")
        with patch.object(bot, "GEMINI_API_KEY", "fake"), patch.object(bot, "RATE_MODELS", ["test"]), \
                patch.object(bot, "QUOTA_FALLBACK", False), patch.object(bot.requests, "post", return_value=resp), \
                patch.object(bot, "BOT_TOKEN", "fake"), patch.object(bot, "ADMIN_CHAT_ID", "test-admin"), \
                patch.object(bot, "tg") as telegram:
            bot.rate_stories([story])
            self.assertFalse(bot.eligible(story, time.time()))
            bot.send_alerts({"alerts": {}})
            telegram.assert_called_once()
            self.assertIn("Резервный режим пока недоступен", telegram.call_args.kwargs["text"])

    def test_quota_fallback_only_logs_by_default(self):
        bot.GEMINI_BLOCK["test"] = time.time() + 7200
        with patch.object(bot, "RATE_MODELS", ["test"]), patch.object(bot, "QUOTA_FALLBACK", True), \
                patch.object(bot, "QUOTA_ALERTS", False):
            bot.quota_problem()
            self.assertFalse(bot.PROBLEMS)
            with patch.object(bot, "QUOTA_FALLBACK", False):
                bot.quota_problem()
                self.assertTrue(any(k.startswith("gemini-quota:") for k in bot.PROBLEMS))

    def test_guardian_film_uses_existing_api_not_blocked_rss(self):
        category = bot.CATEGORY_BY_KEY["movies"]
        source = next(s for s in category["feeds"] if s["name"] == "The Guardian Film")
        self.assertEqual(source["guardian"], {"section": "film"})
        with patch.object(bot, "GUARDIAN_KEY", "test"), patch.object(bot, "guardian_due", return_value=True), \
                patch.object(bot, "guardian_entries", return_value=[]) as api, patch.object(bot.requests, "get") as rss:
            items, error = bot.fetch_feed(category, source)
            self.assertFalse(error)
            api.assert_called_once_with(source)
            rss.assert_not_called()

    def test_429_uses_retry_after_and_preserves_cooldown(self):
        resp = Mock(status_code=429, headers={"Retry-After": "120"})
        resp.json.return_value = {"error": {}}
        with patch.object(bot.requests, "post", return_value=resp) as request:
            with self.assertRaises(bot.QuotaExhausted):
                bot.gemini("test", {}, model="test")
            self.assertGreater(bot.GEMINI_BLOCK["test"], time.time() + 110)
            self.assertEqual(request.call_count, 1)

    def test_cooldown_saved_across_runs(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bot, "STATE_FILE", Path(tmp) / "state.json"):
            state = bot.load_state()
            bot.GEMINI_BUSY["mock"] = time.time() + 300
            bot.save_state(state)
            bot.GEMINI_BUSY.clear()
            bot.load_state()
            self.assertGreater(bot.GEMINI_BUSY["mock"], time.time())

    def test_invalid_primary_translation_uses_offline(self):
        with patch.object(bot, "GEMINI_API_KEY", "fake"), patch.object(bot, "TRANSLATE_TO", "ru"), \
                patch.object(bot, "_gemini_translate", return_value=["English still"]), \
                patch.object(offline_translate, "translate", return_value=["Хорошая новость"]) as fallback, \
                patch.object(bot, "_google_translate") as google:
            result = bot.translate(["Good news"], "en")
            self.assertEqual(result, ["Хорошая новость"])
            fallback.assert_called_once()
            google.assert_not_called()

    def test_google_rate_limit_is_not_retried(self):
        from deep_translator.exceptions import TooManyRequests
        translator = Mock()
        translator.translate.side_effect = TooManyRequests()
        with self.assertRaises(bot.TranslationError):
            bot._translate_chunk(translator, "First")
        with self.assertRaises(bot.TranslationError):
            bot._translate_chunk(translator, "Second")
        translator.translate.assert_called_once()

    def test_digest_prioritizes_post_when_full_text_fails(self):
        item = {"title": "Good news", "lang": "en"}
        calls = []
        def translate(parts, lang):
            calls.append(parts)
            if len(calls) == 1:
                return ["Хорошая новость", "Сегодня произошло важное событие."]
            raise bot.TranslationError("full text unavailable")
        with patch.object(bot, "GEMINI_API_KEY", ""), patch.object(bot, "translate", side_effect=translate):
            post = bot.digest(item, "The news", ["Paragraph 1", "Paragraph 2", "Paragraph 3"])
        self.assertEqual(calls[0], ["Good news", "The news"])
        self.assertEqual(post["paragraphs"], [])
        self.assertEqual(post["title"], "Хорошая новость")

    def test_fallback_rating_preserves_threshold(self):
        now = time.time()
        story = {"category": "games", "importance": None, "world": None, "rate_tries": 0,
                 "first_seen": now - 7200, "members": [{"source": x, "date": now-7200} for x in ("a", "b", "c")],
                 "signals": {}}
        with patch.object(bot, "GEMINI_API_KEY", "fake"), patch.object(bot, "min_score", return_value=8):
            self.assertFalse(bot.eligible(story, now))
            for model in bot.RATE_MODELS:
                bot.GEMINI_BUSY[model] = now + 600
            self.assertTrue(bot.eligible(story, now))
            story["members"] = story["members"][:1]
            self.assertFalse(bot.eligible(story, now))

    def test_failed_publication_retains_story_and_state(self):
        story = {"category": "games", "importance": 9, "world": 9,
                 "first_seen": time.time() - 7200, "members": [], "signals": {}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(bot, "STATE_FILE", Path(tmp) / "state.json"), \
                patch.object(bot, "BOT_TOKEN", "test-token"), patch.object(bot, "CHANNEL_ID", "test-channel"), \
                patch.object(bot, "ADMIN_CHAT_ID", ""), patch.object(bot, "GEMINI_API_KEY", "fake"), \
                patch.object(bot, "prepare", side_effect=lambda state, seen: state["pool"].append(story)), \
                patch.object(bot, "show_top"), patch.object(bot, "choose", return_value=story), \
                patch.object(bot, "as_story", return_value={"main": {}, "members": []}), \
                patch.object(bot, "is_repeat", return_value=None), \
                patch.object(bot, "publish", side_effect=bot.TranslationError("all translators down")), \
                patch.object(bot, "ensure_navigation"), patch.object(bot, "maybe_digest"), \
                patch.object(bot, "tg") as telegram:
            self.assertFalse(bot.run())
            self.assertEqual(len(bot.load_state()["pool"]), 1)
            telegram.assert_not_called()

    def test_offline_preserves_paragraphs_and_empty_lines(self):
        tokenizer = Mock()
        tokenizer.encode.side_effect = lambda v, **k: [list(x) for x in v]
        tokenizer.decode.side_effect = lambda v: "".join(v)
        engine = Mock()
        engine.translate_batch.side_effect = lambda tokens, **k: [Mock(hypotheses=[t]) for t in tokens]
        with patch.object(offline_translate, "_load", return_value=(tokenizer, engine)):
            self.assertEqual(offline_translate.translate(["One. Two.", "", "Three!"]), ["One. Two.", "", "Three!"])


if __name__ == "__main__":
    unittest.main()
