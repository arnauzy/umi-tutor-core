"""UMI tutor conversation contract, synthetic-only, deterministic fallback.

No model call, no network, no raw text storage, no PDF content.
This module is a safe bridge to a later, explicitly enabled AI provider.
"""
from __future__ import annotations
from dataclasses import dataclass
import re
import secrets
import threading
import time

SESSION_LIFETIME = 45 * 60
MAX_SESSIONS = 180
MAX_ANSWER_CHARS = 320
MAX_TURNS = 30
SUBJECTS = ("Математика", "Русский язык", "Литературное чтение")

# Future LLM adapter must obey these policies. Not executed by a model yet.
TUTOR_POLICY = (
    "Ты UMI, терпеливый наставник ученика начальной школы. "
    "Задавай по одному короткому вопросу, возрасту и теме соответствующему. "
    "Не выдавай целиком готовое решение, не придумывай отсутствующее условие задания, "
    "не заявляй, что проверил тетрадь, фото или полный текст учебника. "
    "При ошибке объясни промежуточный шаг и предложи попробовать снова. "
    "Не спрашивай имя, адрес, контакты или другие персональные данные ребёнка. "
    "При неподходящем или опасном запросе мягко прекращай упражнение."
)

PLANS = {
    "Математика": (
        ("Что нужно узнать в задании?", "Сначала найди вопрос в своём учебнике."),
        ("Какие данные известны?", "Посмотри на числа и единицы измерения."),
        ("Какое действие ты выберешь?", "Подумай, нужно сложить, вычесть, умножить или разделить."),
        ("Как проверить решение?", "Поможет обратное действие или приблизительная оценка."),
    ),
    "Русский язык": (
        ("Что нужно сделать в упражнении?", "Найди в условии слово «спиши», «объясни» или «подчеркни»."),
        ("Какое правило пригодится?", "Вспомни похожий пример из урока."),
        ("С чего начнёшь?", "Выполни первую часть задания в тетради."),
        ("Что проверить в записи?", "Перечитай, обрати внимание на орфограммы и окончания."),
    ),
    "Литературное чтение": (
        ("Что спрашивают в упражнении?", "Найди ключевые слова вопроса."),
        ("Какой фрагмент текста пригодится?", "Найди место, где это происходит."),
        ("Как бы ты объяснил ответ своими словами?", "Попробуй ответить коротко, а затем пояснить."),
        ("Чем из текста подтверждается твоя мысль?", "Вспомни поступок героя или отрывок."),
    ),
}

# Reject likely personal identifiers before the answer reaches an application adapter.
PRIVATE_INFO = re.compile(r"(?:https?://|www\.|[^\s@]+@[^\s@]+\.[^\s@]+|\+?\d[\d\s()\-]{7,}\d)", re.I)
NEED_HINT = re.compile(
    r"^\s*(?:не\s+знаю|не\s+понимаю|не\s+понял[а-я]*|не\s+умею|подскажи|помоги|сложно|хз|[?]+)\s*[.!?]*\s*$",
    re.I
)


@dataclass
class _Session:
    id: str
    family_id: str
    child_id: str
    book_id: str
    page: int
    number: str
    subject: str
    topic: str
    grade: int
    expires: float
    step: int = 0
    turns: int = 0
    attempts: int = 0
    hint_count: int = 0


class TutorEngine:
    def __init__(self, clock=None):
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._sessions: dict[str, _Session] = {}

    def _expire(self):
        now = self._clock()
        for key, data in list(self._sessions.items()):
            if data.expires <= now:
                del self._sessions[key]

    @staticmethod
    def _public(s: _Session):
        plan = PLANS[s.subject]
        done = s.step >= len(plan)
        return {
            "session_id": s.id,
            "mode": "rule_based_test_not_ai",
            "subject": s.subject,
            "grade": s.grade,
            "topic": s.topic,
            "page": s.page,
            "number": s.number,
            "step": s.step,
            "total_steps": len(plan),
            "done": done,
            "question": "Ты прошёл все шаги. Проверь запись в тетради!" if done else plan[s.step][0],
            "checks_free_text": False,
            "photo_checked": False,
            "context_persisted": False,
        }

    def create(self, family_id, child_id, book, page, number):
        """book is a server-side, verified textbook record and topic reference."""
        if book.get("subject") not in SUBJECTS:
            return None, "invalid_subject"
        topic = str(book.get("topic", ""))[:130].strip()
        if not topic:
            topic = "упражнение из учебника"
        with self._lock:
            self._expire()
            if len(self._sessions) >= MAX_SESSIONS:
                return None, "tutor_capacity"
            if sum(1 for session in self._sessions.values() if session.family_id == family_id) >= 12:
                return None, "tutor_capacity"
            if sum(1 for session in self._sessions.values()
                   if session.family_id == family_id and session.child_id == child_id) >= 4:
                return None, "tutor_capacity"
            sid = secrets.token_hex(16)
            s = _Session(
                sid, family_id, child_id, str(book["id"]), page, number,
                book["subject"], topic, int(book["grade"]),
                self._clock() + SESSION_LIFETIME,
            )
            self._sessions[sid] = s
            return self._public(s), None

    def get(self, family_id, child_id, sid):
        with self._lock:
            self._expire()
            s = self._sessions.get(sid)
            if not s or s.family_id != family_id or s.child_id != child_id:
                return None
            return self._public(s)

    def turn(self, family_id, child_id, sid, action, answer=""):
        with self._lock:
            self._expire()
            s = self._sessions.get(sid)
            if not s or s.family_id != family_id or s.child_id != child_id:
                return None, "not_found"
            if action not in ("answer", "hint", "next"):
                return None, "invalid_action"
            if s.turns >= MAX_TURNS:
                return {"session": self._public(s), "feedback": "Занятие достигло лимита. Открой новое.", "evaluation": "turn_limit"}, None
            if s.step >= len(PLANS[s.subject]):
                return {"session": self._public(s), "feedback": "Занятие завершено.", "evaluation": "complete"}, None
            if action == "answer":
                if not isinstance(answer, str) or not 1 <= len(answer.strip()) <= MAX_ANSWER_CHARS:
                    return None, "invalid_answer"
                if PRIVATE_INFO.search(answer):
                    return {"session": self._public(s),
                            "feedback": "Пожалуйста, не вводи имена, телефоны, адреса или ссылки. Здесь нужны только учебные ответы.",
                            "evaluation": "personal_info_blocked"}, None
            elif answer not in ("", None):
                return None, "invalid_answer"
            s.turns += 1
            if action == "hint" or (action == "answer" and NEED_HINT.fullmatch(answer)):
                s.hint_count += 1
                return {
                    "session": self._public(s),
                    "feedback": PLANS[s.subject][s.step][1],
                    "evaluation": "hint",
                }, None
            if action == "next":
                s.step += 1
                s.hint_count = 0
                s.attempts = 0
                return {
                    "session": self._public(s),
                    "feedback": "Хорошо, идём дальше.",
                    "evaluation": "skipped",
                }, None
            # No unsound claim to have checked an open-ended child's explanation.
            if len(answer.strip()) < 3:
                s.attempts += 1
                return {
                    "session": self._public(s),
                    "feedback": "Расскажи немного подробнее. Можно ошибаться.",
                    "evaluation": "needs_detail",
                }, None
            s.step += 1
            s.attempts = 0
            s.hint_count = 0
            return {
                "session": self._public(s),
                "feedback": "Спасибо, я прочитал твою мысль. Пока я не умею проверять свободные ответы — продолжим разбор.",
                "evaluation": "unverified_response",
            }, None

    def clear_family(self, family_id):
        with self._lock:
            for sid, s in list(self._sessions.items()):
                if s.family_id == family_id:
                    del self._sessions[sid]

    def clear_child(self, family_id, child_id):
        with self._lock:
            for sid, s in list(self._sessions.items()):
                if s.family_id == family_id and s.child_id == child_id:
                    del self._sessions[sid]
