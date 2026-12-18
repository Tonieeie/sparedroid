"""AI auto-reply in any chat app: Claude answers incoming private messages from your knowledge file.

Same idea as examples.auto_reply (read the notification, answer through its reply box, no app
opened), but the answer comes from Claude instead of keyword rules. Good for a shop's WhatsApp /
Telegram / SMS line: "what time do you open", "do you deliver to X", "how much is Y".

    pip install "sparedroid[ai]"          # or: pip install anthropic
    SPAREDROID_HANDLER=examples.ai_auto_reply
    SPAREDROID_APPS=com.whatsapp,org.telegram.messenger
    ANTHROPIC_API_KEY=sk-ant-...
    SPAREDROID_KNOWLEDGE=examples/knowledge.example.md   (what the bot may say)
    AI_AUTO_REPLY_GROUPS=false                            (optional: also answer in group chats)

What keeps it safe to leave running:

* Answers only from the knowledge file. When the answer isn't there, it sends nothing and
  tells your team (SPAREDROID_ALERT_WEBHOOK) who asked what - a wrong price sent automatically
  is worse than a reply that comes an hour later from a person.
* The recent messages from the notification go along as context, so "and on Sunday?" makes sense.
* The same guards as auto_reply: never answers your own messages, answers each message once,
  private chats only by default, plus SpareDroid's rate limits.
"""

from __future__ import annotations

import logging
import os
import time

from sparedroid import Notification

from . import auto_reply, claude_qa

log = logging.getLogger("sparedroid.ai_auto_reply")

SYSTEM = """你在替一家店回复顾客发来的私信（WhatsApp、Telegram、短信等）。

只根据下面 <knowledge> 里的资料回答。资料里没有的内容（尤其是价格、库存、时间、承诺），
不要猜，只回复「HANDOFF」这一个词，系统会转给店员。

回复要求：
- 用顾客的语言回复（顾客写英文就回英文）
- 口语化、友善，一般 1–3 句，最多 120 字
- 纯文字，不要 Markdown（聊天软件里显示不出来）
- 不要说你是 AI、模型，也不要提「资料」

<knowledge>
{knowledge}
</knowledge>"""


def _conversation(n: Notification, limit: int = 6) -> str:
    """The last few messages the notification carries, oldest first, as plain lines."""
    messages = (n.raw.get("messages") or [])[-limit:]
    if not messages:
        return f"{n.title}: {n.text}"
    lines = []
    for m in messages:
        who = m.get("sender") or "店里（我们）"
        lines.append(f"{who}: {m.get('text') or ''}")
    return "\n".join(lines)


def on_notification(n: Notification, bot) -> None:
    groups = os.environ.get("AI_AUTO_REPLY_GROUPS", "").lower() in ("1", "true", "yes")
    if not auto_reply.should_answer(n, groups=groups):
        return
    content = f"对话（最后一条是要回复的）：\n{_conversation(n)}"
    answer = claude_qa.ask(SYSTEM.format(knowledge=claude_qa._knowledge()), content)
    if not answer or "HANDOFF" in answer:
        bot.alert(f"**SpareDroid**: {n.app} 里 {n.chat} 的消息需要人工回复：{n.latest[:200]}")
        return
    if bot.quick_reply(n, answer):
        auto_reply.remember_sent(n, answer, now=time.time())
        log.info("AI auto-replied to %s in %s", n.chat, n.app)
