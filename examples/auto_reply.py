"""Auto-reply in any chat app: keyword answers plus an "I'm away" message, sent from the notification.

The phone reads every new-message notification from the apps you allow-list and answers through the
notification's own reply box - no unlocking, no opening the app. Works with apps whose notifications
have a "Reply" button: WhatsApp, Telegram, Signal, Messenger, Google Messages (SMS), LINE, Slack, ...
(WeChat's Android notifications have no reply box, so it is skipped automatically.)

    SPAREDROID_HANDLER=examples.auto_reply
    SPAREDROID_APPS=com.whatsapp,org.telegram.messenger,com.google.android.apps.messaging
    AUTO_REPLY_RULES=examples/auto_reply.example.json      (optional; this is the default)

What the rules file holds (see auto_reply.example.json):

* ``rules``  - keyword lists and the answer for each, checked in order; first match wins
* ``away``   - an "I'll get back to you" message for when nothing matched, only outside ``hours``
               and at most once per chat per ``cooldown_minutes``
* ``groups`` - also answer in group chats (default false: auto-replies in groups annoy people)

How it avoids the classic auto-reply accidents:

* Never answers your own messages. After a reply, the app updates the notification with that reply
  in it; ``Notification.from_me`` spots that, and the bot also remembers what it just sent.
* Answers each incoming message once, even when the app re-posts the same notification.
* The same keyword answer goes to the same chat at most once every 10 minutes, so two bots
  auto-replying to each other stop after one round.
* SpareDroid's per-chat and global rate limits still apply on top.

Use a dedicated phone number / account, as with WeCom. Replies go out as you.
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime
from pathlib import Path

from sparedroid import Notification

log = logging.getLogger("sparedroid.auto_reply")

# Apps handled elsewhere: WeCom groups go through SpareDroid's @mention flow, not this.
SKIP_APPS = {"com.tencent.wework"}
RULE_COOLDOWN_S = 10 * 60
SEEN_FOR_S = 30 * 60

_seen: dict[tuple[str, str, str], float] = {}     # (app, chat, message) -> when we first saw it
_sent: dict[tuple[str, str], list[tuple[float, str]]] = {}  # (app, chat) -> [(when, text we sent)]
_last: dict[tuple[str, str, str], float] = {}     # (app, chat, rule) -> when we last used it


def rules() -> dict:
    path = Path(os.environ.get("AUTO_REPLY_RULES") or Path(__file__).with_name("auto_reply.example.json"))
    return json.loads(path.read_text(encoding="utf-8"))


def _norm(s: str) -> str:
    return " ".join(s.split()).lower()


def should_answer(n: Notification, *, groups: bool = False, now: float | None = None) -> bool:
    """Shared guard for auto-reply handlers: a new message from someone else, that we can answer."""
    now = time.time() if now is None else now
    if n.app in SKIP_APPS or not n.chat or not n.can_quick_reply or n.from_me:
        return False
    if n.is_group and not groups:
        return False
    latest = _norm(n.latest)
    if not latest:
        return False
    chat = (n.app, n.chat)
    if any(latest == _norm(t) and now - at < SEEN_FOR_S for at, t in _sent.get(chat, [])):
        return False  # our own reply, echoed back in an updated notification
    key = (n.app, n.chat, latest)
    for k, at in list(_seen.items()):
        if now - at > SEEN_FOR_S:
            del _seen[k]
    if key in _seen:
        return False  # the app re-posted the same message
    _seen[key] = now
    return True


def remember_sent(n: Notification, text: str, *, now: float | None = None) -> None:
    now = time.time() if now is None else now
    log_ = _sent.setdefault((n.app, n.chat), [])
    log_.append((now, text))
    del log_[:-5]


def _in_hours(spec: str, days: str, when: datetime) -> bool:
    """``spec`` like "09:00-18:00"; ``days`` like "mon-fri" or "mon,wed,fri". Empty = always."""
    names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    if days:
        allowed: set[int] = set()
        for part in days.lower().split(","):
            a, _, b = part.strip().partition("-")
            i, j = names.index(a), names.index(b or a)
            allowed.update(range(i, j + 1))
        if when.weekday() not in allowed:
            return False
    if not spec:
        return True
    start, _, end = spec.partition("-")
    now_hm = when.strftime("%H:%M")
    return start <= now_hm < end


def pick(n: Notification, cfg: dict, *, now: float, when: datetime) -> tuple[str, str] | None:
    """(rule name, reply) for this message, or None to stay quiet."""
    text = _norm(n.latest)
    for i, rule in enumerate(cfg.get("rules", [])):
        if any(_norm(k) in text for k in rule.get("keywords", [])):
            name = rule.get("name") or f"rule{i}"
            if now - _last.get((n.app, n.chat, name), 0) < RULE_COOLDOWN_S:
                return None
            return name, rule["reply"]
    away = cfg.get("away") or {}
    if not away.get("text"):
        return None
    if _in_hours(away.get("hours", ""), away.get("days", ""), when):
        return None  # during office hours a human answers
    if now - _last.get((n.app, n.chat, "away"), 0) < away.get("cooldown_minutes", 120) * 60:
        return None
    return "away", away["text"]


def on_notification(n: Notification, bot) -> None:
    cfg = rules()
    now = time.time()
    if not should_answer(n, groups=bool(cfg.get("groups")), now=now):
        return
    choice = pick(n, cfg, now=now, when=datetime.now())
    if choice is None:
        return
    name, reply = choice
    if bot.quick_reply(n, reply):
        _last[(n.app, n.chat, name)] = now
        remember_sent(n, reply, now=now)
        log.info("auto-replied (%s) to %s in %s", name, n.chat, n.app)
