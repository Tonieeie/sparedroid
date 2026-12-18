"""Auto-reply in any chat app: bot.quick_reply plus the auto_reply / ai_auto_reply examples."""

import uuid
from datetime import datetime
from types import SimpleNamespace

import pytest

from examples import auto_reply
from sparedroid import Notification
from sparedroid.bot import Bot
from sparedroid.config import Config
from sparedroid.features import FeatureDisabled, parse
from sparedroid.store import Store

WA = "com.whatsapp"
TG = "org.telegram.messenger"


def ev(kind, payload):
    return {"event_id": uuid.uuid4().hex, "type": kind, "payload": payload}


@pytest.fixture
def make(tmp_path):
    def _make(features="default", **hooks):
        alerts = []
        cfg = Config(token="t" * 32, bot_name="bot", chats=frozenset({"群"}), data_dir=tmp_path,
                     apps=("com.tencent.wework", WA, TG), features=parse(features))
        return Bot(cfg, Store(tmp_path / "db"), lambda m, b: None, alert=alerts.append, hooks=hooks), alerts
    return _make


@pytest.fixture(autouse=True)
def fresh_state():
    for d in (auto_reply._seen, auto_reply._sent, auto_reply._last):
        d.clear()


def msg(text, chat="Alice", app=WA, *, sender="Alice", group=False, quick=True, history=()):
    messages = [{"text": t, "sender": s} for s, t in history] + [{"text": text, "sender": sender}]
    return Notification(app=app, title=chat, text=text, chat=chat, mentioned=False, posted_at=0,
                        raw={"can_quick_reply": quick, "is_group": group, "messages": messages})


# ---- bot.quick_reply ----

def test_quick_reply_targets_the_app_and_never_falls_back_to_the_ui(make):
    bot, _ = make()
    bot.quick_reply(msg("hi"), "hello!")
    [cmd] = bot.commands()
    assert cmd["type"] == "quick_reply"
    assert cmd["args"]["chat"] == "Alice" and cmd["args"]["app"] == WA and cmd["args"]["text"] == "hello!"


def test_quick_reply_respects_feature_switch_and_rate_limit(make):
    bot, _ = make("default,-quick_reply")
    with pytest.raises(FeatureDisabled):
        bot.quick_reply(msg("hi"), "x")
    bot, alerts = make()
    bot.cfg.per_chat_per_minute = 1
    assert bot.quick_reply(msg("hi"), "one") and bot.quick_reply(msg("hi"), "two") == ""
    assert len(alerts) == 1 and "rate limit" in alerts[0]


def test_failed_quick_reply_alerts_instead_of_crashing(make):
    bot, alerts = make()
    bot.quick_reply(msg("hi"), "hello!")
    [cmd] = bot.commands()
    bot.handle_events([ev("command_result", {"command_id": cmd["id"], "type": "quick_reply", "ok": False,
                                             "error": "no_quick_reply", "message": "no reply button"})])
    assert len(alerts) == 1 and "auto-reply" in alerts[0] and "hello!" in alerts[0]


def test_notification_helpers():
    n = msg("在吗", history=[("Alice", "你好"), (None, "您好！")])
    assert (n.sender, n.latest, n.from_me, n.can_quick_reply) == ("Alice", "在吗", False, True)
    assert msg("好的", sender=None).from_me  # our own reply, echoed back by the app


# ---- examples.auto_reply ----

class FakeBot:
    def __init__(self):
        self.sent, self.alerts = [], []

    def quick_reply(self, n, text, **kw):
        self.sent.append((n.chat, text))
        return "cmd"

    def alert(self, text):
        self.alerts.append(text)


@pytest.fixture
def rules_file(tmp_path, monkeypatch):
    path = tmp_path / "rules.json"
    path.write_text('''{"rules": [{"name": "hours", "keywords": ["营业时间", "opening hours"],
                       "reply": "9:00-18:00"}],
                       "away": {"text": "稍后回复您", "hours": "09:00-18:00", "days": "mon-fri",
                                "cooldown_minutes": 60}}''', encoding="utf-8")
    monkeypatch.setenv("AUTO_REPLY_RULES", str(path))
    return path


def at(monkeypatch, iso):
    when = datetime.fromisoformat(iso)
    monkeypatch.setattr(auto_reply, "datetime", SimpleNamespace(now=lambda: when))


def test_keyword_answer_once_per_message(rules_file, monkeypatch):
    at(monkeypatch, "2026-12-16T10:00")  # Wednesday, office hours
    bot = FakeBot()
    auto_reply.on_notification(msg("What are your opening hours?"), bot)
    auto_reply.on_notification(msg("What are your opening hours?"), bot)  # app re-posted it
    assert bot.sent == [("Alice", "9:00-18:00")]


def test_never_answers_itself(rules_file, monkeypatch):
    at(monkeypatch, "2026-12-16T22:00")
    bot = FakeBot()
    auto_reply.on_notification(msg("营业时间？"), bot)
    auto_reply.on_notification(msg("9:00-18:00", sender=None), bot)  # Android: own message, no sender
    auto_reply.on_notification(msg("9:00-18:00", sender="Me"), bot)  # app that names you: text match
    assert bot.sent == [("Alice", "9:00-18:00")]


def test_away_message_only_outside_hours_and_with_cooldown(rules_file, monkeypatch):
    bot = FakeBot()
    at(monkeypatch, "2026-12-16T10:00")
    auto_reply.on_notification(msg("在吗"), bot)
    assert bot.sent == []  # office hours: a person answers
    at(monkeypatch, "2026-12-19T10:00")  # Saturday
    auto_reply.on_notification(msg("在吗"), bot)
    auto_reply.on_notification(msg("有人吗"), bot)  # within the cooldown
    assert bot.sent == [("Alice", "稍后回复您")]


def test_skips_groups_wecom_and_chats_without_a_reply_box(rules_file, monkeypatch):
    at(monkeypatch, "2026-12-16T22:00")
    bot = FakeBot()
    auto_reply.on_notification(msg("营业时间", group=True), bot)
    auto_reply.on_notification(msg("营业时间", app="com.tencent.wework"), bot)
    auto_reply.on_notification(msg("营业时间", quick=False), bot)
    assert bot.sent == []


def test_same_name_in_two_apps_is_two_chats(rules_file, monkeypatch):
    at(monkeypatch, "2026-12-16T10:00")
    bot = FakeBot()
    auto_reply.on_notification(msg("营业时间", app=WA), bot)
    auto_reply.on_notification(msg("营业时间", app=TG), bot)
    assert len(bot.sent) == 2


def test_example_rules_file_is_the_default(monkeypatch):
    monkeypatch.delenv("AUTO_REPLY_RULES", raising=False)
    data = auto_reply.rules()
    assert data["rules"] and data["away"]["text"] and data["groups"] is False


# ---- examples.ai_auto_reply ----

def test_ai_auto_reply_answers_with_context_or_hands_off(monkeypatch):
    pytest.importorskip("anthropic")
    from examples import ai_auto_reply, claude_qa

    seen = []
    monkeypatch.setattr(claude_qa, "ask", lambda system, content: seen.append(content) or "周日 10 点开门哦")
    bot = FakeBot()
    ai_auto_reply.on_notification(msg("那周日呢？", history=[("Alice", "你们几点开门"), (None, "工作日 9 点")]), bot)
    assert bot.sent == [("Alice", "周日 10 点开门哦")]
    assert "Alice: 你们几点开门" in seen[0] and "店里（我们）: 工作日 9 点" in seen[0]

    monkeypatch.setattr(claude_qa, "ask", lambda system, content: "HANDOFF")
    ai_auto_reply.on_notification(msg("能便宜点吗"), bot)
    assert len(bot.sent) == 1 and len(bot.alerts) == 1 and "能便宜点吗" in bot.alerts[0]
