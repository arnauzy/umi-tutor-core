import unittest
from umi_core import TutorEngine
from umi_core.tutor_engine import MAX_TURNS, MAX_ANSWER_CHARS, SESSION_LIFETIME

class TestTutorEngine(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.tutor = TutorEngine(clock=lambda: self.now)
        self.book = {"id": "synthetic-task", "subject": "Математика",
                     "topic": "Addition", "grade": 3}
        self.s, error = self.tutor.create("f1", "c1", self.book, 1, "1")
        self.assertIsNone(error)
        self.sid = self.s["session_id"]

    def turn(self, action, answer=""):
        return self.tutor.turn("f1", "c1", self.sid, action, answer)

    def test_create_returns_not_ai_and_no_claims(self):
        self.assertEqual(self.s["mode"], "rule_based_test_not_ai")
        for field in ("checks_free_text", "photo_checked", "context_persisted"):
            self.assertFalse(self.s[field])
        self.assertEqual(self.s["step"], 0)

    def test_hint_does_not_progress(self):
        result, error = self.turn("hint")
        self.assertIsNone(error)
        self.assertEqual(result["evaluation"], "hint")
        self.assertEqual(result["session"]["step"], 0)

    def test_hesitation_requests_hint(self):
        result, error = self.turn("answer", "Не знаю")
        self.assertIsNone(error)
        self.assertEqual(result["evaluation"], "hint")

    def test_short_answer_requests_detail(self):
        result, _ = self.turn("answer", "да")
        self.assertEqual(result["evaluation"], "needs_detail")
        self.assertEqual(result["session"]["step"], 0)

    def test_answer_not_graded(self):
        result, _ = self.turn("answer", "Это неверный ответ")
        self.assertEqual(result["evaluation"], "unverified_response")
        self.assertFalse(result["session"]["checks_free_text"])

    def test_next_marked_skipped(self):
        result, _ = self.turn("next")
        self.assertEqual(result["evaluation"], "skipped")
        self.assertEqual(result["session"]["step"], 1)

    def test_complete_requires_four_steps(self):
        for _ in range(4):
            result, error = self.turn("next")
            self.assertIsNone(error)
        self.assertTrue(result["session"]["done"])
        result, _ = self.turn("hint")
        self.assertEqual(result["evaluation"], "complete")

    def test_parent_scope_isolation(self):
        self.assertIsNone(self.tutor.get("f2", "c1", self.sid))
        self.assertEqual(self.tutor.turn("f2", "c1", self.sid, "next"), (None, "not_found"))
        self.assertIsNone(self.tutor.get("f1", "c2", self.sid))

    def test_session_expiration(self):
        self.now = SESSION_LIFETIME
        self.assertIsNone(self.tutor.get("f1", "c1", self.sid))

    def test_clear_family(self):
        other, _ = self.tutor.create("f2", "c1", self.book, 1, "1")
        self.tutor.clear_family("f1")
        self.assertIsNone(self.tutor.get("f1", "c1", self.sid))
        self.assertIsNotNone(self.tutor.get("f2", "c1", other["session_id"]))

    def test_clear_child(self):
        other, _ = self.tutor.create("f1", "c2", self.book, 1, "1")
        self.tutor.clear_child("f1", "c1")
        self.assertIsNone(self.tutor.get("f1", "c1", self.sid))
        self.assertIsNotNone(self.tutor.get("f1", "c2", other["session_id"]))

    def test_session_scope_capacity(self):
        for _ in range(3):
            _, error = self.tutor.create("f1", "c1", self.book, 1, "1")
            self.assertIsNone(error)
        self.assertEqual(self.tutor.create("f1", "c1", self.book, 1, "1"), (None, "tutor_capacity"))

    def test_private_info_patterns_do_not_progress(self):
        for value in ("example@example.invalid", "https://example.invalid", "+1 202 555 0100"):
            result, error = self.turn("answer", value)
            self.assertIsNone(error)
            self.assertEqual(result["evaluation"], "personal_info_blocked")
            self.assertEqual(result["session"]["step"], 0)

    def test_action_and_answer_validation(self):
        self.assertEqual(self.turn("unexpected"), (None, "invalid_action"))
        self.assertEqual(self.turn("answer", ""), (None, "invalid_answer"))
        self.assertEqual(self.turn("answer", "x" * (MAX_ANSWER_CHARS + 1)), (None, "invalid_answer"))
        self.assertEqual(self.turn("hint", "unexpected text"), (None, "invalid_answer"))

    def test_turn_limit(self):
        for _ in range(MAX_TURNS):
            result, error = self.turn("hint")
            self.assertIsNone(error)
        result, error = self.turn("hint")
        self.assertEqual(result["evaluation"], "turn_limit")

    def test_unknown_subject(self):
        bad = dict(self.book, subject="Unknown")
        self.assertEqual(self.tutor.create("f1", "c1", bad, 1, "1"), (None, "invalid_subject"))

    def test_answer_text_not_retained(self):
        self.turn("answer", "SYNTHETIC_ANSWER_MARKER")
        self.assertNotIn("SYNTHETIC_ANSWER_MARKER", repr(self.tutor._sessions))

    def test_russian_and_reading_plans(self):
        for subject in ("Русский язык", "Литературное чтение"):
            s, error = self.tutor.create("f2", "c3", dict(self.book, subject=subject), 1, "1")
            self.assertIsNone(error)
            self.assertEqual(s["subject"], subject)
            self.assertEqual(s["total_steps"], 4)

if __name__ == "__main__":
    unittest.main()
