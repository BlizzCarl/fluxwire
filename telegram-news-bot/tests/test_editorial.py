import os
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, Mock

import bot
import editorial


def story(category, title, *, topic=None, world=None, sources=("A",), summary="", age=2, signals=None):
    now = time.time()
    return {"category": category, "importance": topic, "world": world, "rate_tries": 0,
            "first_seen": now - age * 3600, "members": [
                {"source": name, "title": title, "summary": summary,
                 "text": title + " " + summary, "link": f"https://example.test/{name}",
                 "date": now-age*3600} for name in sources],
            "signals": signals or {}}


class EditorialTests(unittest.TestCase):
    def setUp(self):
        self.now = time.time()
        self.no_gemini = patch.object(bot, "GEMINI_API_KEY", "")
        self.no_gemini.start()
        self.addCleanup(self.no_gemini.stop)
        self.threshold = patch.object(bot, "min_score", side_effect=lambda cat: bot.CATEGORY_MIN_SCORE[cat])
        self.threshold.start()
        self.addCleanup(self.threshold.stop)

    def test_science_routine_not_promoted_by_reposts(self):
        s = story("science", "Astronomers discover a distant exoplanet orbiting a star",
                  sources=("A", "B", "C", "D", "E"), signals={"trends": 20})
        self.assertFalse(bot.eligible(s, self.now))
        s.update(importance=5, world=4)
        self.assertFalse(bot.eligible(s, self.now))
        s.update(importance=8, world=5)
        self.assertFalse(bot.eligible(s, self.now))

    def test_important_science_passes_even_without_gemini(self):
        s = story("science", "FDA approves new cancer treatment after successful clinical trial")
        self.assertTrue(bot.eligible(s, self.now))
        s = story("science", "Scientists report the first confirmed detection of gravitational waves")
        self.assertTrue(bot.eligible(s, self.now))

    def test_ordinary_mouse_study_rejected(self):
        s = story("science", "New study reports possible benefit in mice", sources=("A","B","C"))
        self.assertFalse(bot.eligible(s, self.now))

    def test_f1_significant_events_vs_rumor(self):
        race = story("sport", "Formula 1: Ferrari wins the Grand Prix after thrilling race", age=0.1)
        self.assertTrue(bot.eligible(race, self.now))
        interview = story("sport", "F1: Verstappen reveals Christmas plans", sources=("A","B","C"))
        self.assertFalse(bot.eligible(interview, self.now))

    def test_harry_potter_review_and_release_are_wanted(self):
        review = story("movies", "Harry Potter series reviews are in: Rotten Tomatoes score revealed", age=0.1)
        self.assertTrue(bot.eligible(review, self.now))
        release = story("movies", "Harry Potter series premieres today")
        self.assertTrue(bot.eligible(release, self.now))
        self.assertTrue(editorial.distinct_milestone("movies", release["members"][0]["title"], review["members"][0]["title"]))
        self.assertFalse(editorial.distinct_milestone("movies", "Harry Potter series review", "Harry Potter critic reviews"))

    def test_entertainment_rating_independent_of_franchise_name(self):
        for suffix in (" premieres today", " official trailer revealed", " reviews are in: Rotten Tomatoes score revealed",
                       " star says she likes filming", " studio shuts down"):
            with self.subTest(suffix=suffix):
                hp = story("movies", "Harry Potter" + suffix)
                original = story("movies", "North Harbor" + suffix)
                self.assertEqual(editorial.fallback_rating(hp), editorial.fallback_rating(original))
                self.assertEqual(bot.eligible(hp, self.now), bot.eligible(original, self.now))
        for suffix in (" release date announced", " reviews are in", " actor says he hopes to return"):
            self.assertEqual(editorial.fallback_rating(story("games", "GTA VI" + suffix)),
                             editorial.fallback_rating(story("games", "North Harbor" + suffix)))

    def test_actual_interview_does_not_get_special_treatment(self):
        s = story("movies", "Janet McTeer, Who Plays Professor McGonagall in ‘Harry Potter’ Series, Says She Can't Out-Maggie Maggie Smith")
        self.assertEqual(editorial.fallback_rating(s)[0], 5)
        self.assertFalse(bot.eligible(s, self.now))
        self.assertNotIn("Гарри Поттер", bot.RATE_PROMPT)
        self.assertNotIn("GTA", bot.RATE_PROMPT)

    def test_repeated_subject_and_source_favor_equally_relevant_new_story(self):
        repeated = story("movies", "‘Harry Potter’ Series premieres today", topic=9, world=6, sources=("Variety",))
        fresh = story("movies", "‘North Harbor’ Series premieres today", topic=9, world=6, sources=("Deadline",))
        history = [{"ts": self.now-100-i*900, "title":"‘Harry Potter’ Series News", "source":"variety"} for i in range(3)]
        self.assertGreater(editorial.repetition_penalty(repeated, history, self.now), 0)
        self.assertEqual(editorial.repetition_penalty(fresh, history, self.now), 0)
        order = [{"key":"movies"}]
        self.assertIs(bot.choose([repeated, fresh], order, self.now, [], history), fresh)
        # Not a quota: if only the repeated topic is worthy, it can still be published.
        self.assertIs(bot.choose([repeated], order, self.now, [], history), repeated)
        repeated.update(importance=10, world=9)
        self.assertIs(bot.choose([fresh, repeated], order, self.now, [], history), repeated)

    def test_diversity_not_tied_to_specific_name(self):
        for name in ("Harry Potter", "North Harbor", "Star Wars"):
            current = story("movies", f"‘{name}’ Official Trailer", topic=9, world=5, sources=("Variety",))
            previous = [{"ts":self.now-60, "title":f"‘{name}’ announces cast", "source":"variety"}]
            self.assertAlmostEqual(editorial.repetition_penalty(current, previous, self.now), 1.90)

    def test_diversity_expires_and_independent_sources_help(self):
        repeat = story("movies", "North Harbor premiere", sources=("Variety", "Deadline"))
        history = [{"ts": self.now-60, "title": "Other Movie", "source": "variety"}]
        self.assertEqual(editorial.repetition_penalty(repeat, history, self.now), 0)
        self.assertEqual(editorial.repetition_penalty(repeat, [{"ts":self.now-7*3600,
                        "title":"North Harbor premiere", "source":"variety"}], self.now), 0)

    def test_dedicated_review_feed_detects_unlabelled_review(self):
        review = story("games", "New Harry Potter Hogwarts adventure shines", sources=("GameSpot Reviews",))
        self.assertTrue(bot.eligible(review, self.now))
        self.assertEqual(editorial.item_milestone(review["members"][0]), "review")
        self.assertTrue(editorial.distinct_events("games", review["members"][0], {"title": "Hogwarts game released", "milestone":"release"}))

    def test_routine_stock_market_does_not_pass(self):
        s = story("world", "Sugar cane company shares rise 0.4% on Tuesday")
        self.assertFalse(bot.eligible(s, self.now))
        stock = story("tech", "Take-Two shares plunge after GTA VI delayed")
        self.assertTrue(bot.eligible(stock, self.now))

    def test_global_news_overrides_personal_preference_and_rotation(self):
        film = story("movies", "Harry Potter premieres", topic=10, world=6, sources=("A","B","C"))
        global_event = story("world", "Ceasefire agreement reached", topic=5, world=9, age=0.1)
        order = [{"key":"movies"}, {"key":"world"}]
        self.assertIs(bot.choose([film, global_event], order, self.now), global_event)
        self.assertIs(bot.choose([film, global_event], [{"key":"movies"}], self.now), film)

    def test_global_ranking_not_first_category(self):
        weak = story("sport", "A tournament result", topic=7, world=5, sources=("A","B"))
        strong = story("games", "GTA VI release date announced", topic=10, world=7)
        self.assertIs(bot.choose([weak, strong], [{"key":"sport"}, {"key":"games"}], self.now), strong)

    def test_live_feed_examples_avoid_roundups_and_obscure_appointments(self):
        for category, title in (
            ("sport", "Bristol City appoint Oxford's Ramsey as head coach"),
            ("movies", "The 100 Most-Watched Primetime Telecasts of 2026: Football, World Cup, Oscars"),
            ("games", "Doctor Doom Actor Officially Calls for Shelved Fantastic Four Movie to Be Released"),
        ):
            s = story(category, title, sources=("A", "B", "C"))
            self.assertFalse(bot.eligible(s, self.now), title)

    def test_single_trusted_major_world_development_not_dropped(self):
        s = story("world", "Russia and Ukraine carry out deadly strikes ahead of new year ceasefire",
                  sources=("BBC News",), age=0.1)
        self.assertTrue(bot.eligible(s, self.now))
        self.assertEqual(bot.story_ratings(s)[1], 9)

    def test_strong_personal_story_not_blocked_by_dynamic_threshold(self):
        s = story("movies", "Harry Potter: official premiere date announced", topic=9, world=6, age=0.1)
        with patch.object(bot, "min_score", return_value=12):
            self.assertTrue(bot.eligible(s, self.now))

    def test_run_selects_local_f1_story_not_routine_science(self):
        race = story("sport", "Formula 1: Ferrari wins the Grand Prix after thrilling race", age=0.1)
        dull = story("science", "Astronomers discover distant exoplanet orbiting star",
                     sources=("A", "B", "C", "D"), signals={"trends":10})
        for item in (race, dull):
            item["rating_v"] = bot.RATING_V
        now = time.time()
        def seed(state, seen):
            state["pool"] = [dull, race]
        def pretend_story(pooled):
            self.assertIs(pooled, race)
            return {"main": pooled["members"][0], "members": pooled["members"]}
        with tempfile.TemporaryDirectory() as tmp, patch.object(bot, "STATE_FILE", Path(tmp) / "state.json"), \
                patch.object(bot, "BOT_TOKEN", "test-token"), patch.object(bot, "CHANNEL_ID", "test-channel"), \
                patch.object(bot, "ADMIN_CHAT_ID", ""), patch.object(bot, "prepare", side_effect=seed), \
                patch.object(bot, "show_top"), patch.object(bot, "as_story", side_effect=pretend_story), \
                patch.object(bot, "is_repeat", return_value=None), \
                patch.object(bot, "publish", return_value={"title":"Феррари выигрывает Гран-при","url":"https://example.test","msg":1,"told":"Тест"}) as publish, \
                patch.object(bot, "ensure_navigation"), patch.object(bot, "maybe_digest"), patch.object(bot, "tg") as telegram:
            self.assertTrue(bot.run())
            publish.assert_called_once()
            self.assertEqual(publish.call_args.args[0]["key"], "sport")
            self.assertEqual(len(bot.load_state()["pool"]), 1)
            self.assertEqual(bot.load_state()["recent_publications"][0]["category"], "sport")
            self.assertEqual(bot.load_state()["pool"][0]["category"], "science")
            telegram.assert_not_called()

    def test_rating_version_migration_preserves_dedup_and_publication_state(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            old = story("movies", "Harry Potter", topic=7, world=6)
            old["rating_v"] = 2
            path.write_text(json.dumps({"rating_v":2, "pool":[old], "posted":["old-link"],
                                        "recent":[{"title":"Already posted","ts":time.time()}],
                                        "history":{"movies":[[1,2]]}}))
            with patch.object(bot, "STATE_FILE", path):
                state = bot.load_state()
            self.assertIsNone(state["pool"][0]["importance"])
            self.assertEqual(state["posted"], ["old-link"])
            self.assertEqual(state["recent"][0]["title"], "Already posted")
            self.assertEqual(state["history"], {})

    def test_publications_in_same_group_not_counted_as_independent(self):
        self.assertEqual(editorial.source_count(story("sport", "F1 news", sources=("Motorsport", "Autosport", "BBC Formula 1"))), 2)
        self.assertEqual(editorial.source_count(story("games", "Game news", sources=("GameSpot", "GameSpot Reviews"))), 1)

    def test_report_not_sent_to_public_channel(self):
        state = {"editorial_stats":{"since": self.now - 86400, "published": 5}}
        with patch.object(bot, "ADMIN_CHAT_ID", "same"), patch.object(bot, "CHANNEL_ID", "same"), \
                patch.object(bot, "DIGEST_HOUR", 0), patch.object(bot, "tg") as send:
            bot.maybe_editorial_report(state)
            send.assert_not_called()

    def test_report_once_per_day_and_reset_after_success(self):
        state = {"editorial_stats":{"since": self.now-86400, "published": 5}}
        with patch.object(bot, "ADMIN_CHAT_ID", "private"), patch.object(bot, "CHANNEL_ID", "public"), \
                patch.object(bot, "DIGEST_HOUR", 0), patch.object(bot, "tg") as send:
            bot.maybe_editorial_report(state)
            bot.maybe_editorial_report(state)
            send.assert_called_once()
            self.assertEqual(send.call_args.kwargs["chat_id"], "private")
            self.assertIn("Постов: 5", send.call_args.kwargs["text"])
            self.assertNotIn("published", state["editorial_stats"])

    def test_stat_report_preserves_count_if_send_fails(self):
        state = {"editorial_stats":{"since": self.now-86400, "published": 5}}
        with patch.object(bot, "ADMIN_CHAT_ID", "private"), patch.object(bot, "CHANNEL_ID", "public"), \
                patch.object(bot, "DIGEST_HOUR", 0), patch.object(bot, "tg", side_effect=RuntimeError("test")):
            bot.maybe_editorial_report(state)
            self.assertEqual(state["editorial_stats"]["published"], 5)
            self.assertNotIn("editorial_report_date", state)

    def test_selective_business_feed(self):
        now = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
        rss = f"""<rss version="2.0"><channel><title>Test</title>
        <item><title>Sugar cane company shares rise</title><link>https://example.test/a</link><pubDate>{now}</pubDate></item>
        <item><title>Apple announces major price cut</title><link>https://example.test/b</link><pubDate>{now}</pubDate></item></channel></rss>"""
        response = Mock(content=rss.encode())
        with patch.object(bot.requests, "get", return_value=response):
            results, error = bot.fetch_feed({"key":"world"}, {"name":"BBC Business","url":"https://example.test","business_selective":True})
        self.assertIsNone(error)
        self.assertEqual([x["title"] for x in results], ["Apple announces major price cut"])


if __name__ == "__main__":
    unittest.main()
