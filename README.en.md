<div align="center">

# SpareDroid

**WeCom / WeChat automation and customer-service bots, run by a spare Android phone**

When someone @-mentions it in a group, it reads the message, asks your code (or Claude) what to say,
and sends the reply. Orders, quotes, FAQs, files after the job is done: a few lines of Python on your server.

| | Status |
|---|---|
| **WeCom / 企业微信** (`com.tencent.wework`) | ✅ Main use case, long-running on a real phone. Works in external groups, which WeCom's official bots can't join |
| **WeChat / 微信** (`com.tencent.mm`) | 🧪 Experimental: the same flow (open the chat from the notification, type, tap Send), **not yet verified on a real phone**. WeChat is stricter about automation; try it on a spare account |
| WhatsApp / Telegram / SMS ... | Auto-reply through the notification's reply box (see below) |

Underneath it is generic: it listens to notifications, reads screens, and taps and types, only in the apps
you allow-list, so it can also wire other apps without an API into your systems.

[中文](README.md) · [Quick start](#quick-start) · [Write your own logic](#write-your-own-logic)

</div>

![SpareDroid](docs/media/hero.png)

## What it does

**AI customer service**: answers from your knowledge file, hands off to a human when unsure

![AI demo](docs/media/demo-ai.gif)

**Order intake**: order in the group → validated → saved; quote-reply the result when done, send files back

![Order demo](docs/media/demo-order.gif)

<sub>Illustrative animations (simplified UI, not WeCom screenshots). Real screen recordings coming.</sub>

![Architecture](docs/architecture.svg)

<details>
<summary>As text</summary>

```text
Customer  @bot what are your opening hours?
Bot       @Customer Weekdays 9:00–18:00 😊                      ← Claude answers from your knowledge file

Customer  @bot
          #order  name: Zhang San  phone: 138…  product: Standard  qty: 2
Bot       [quoting ↑] @Customer Got Zhang San's order 🎉        ← row added to your sheet
          …two hours later…
Bot       [quoting ↑] @Customer Done: https://…/invoice         ← your system finished; reply lands on the original
Bot       [📄 quote_zhangsan.pdf]                                ← files too, even days later
```

</details>

| | |
|---|---|
| **Works in external groups** | It is just a group member, so none of the official-bot restrictions apply |
| **Only answers when @-mentioned** | Normal group chatter is left alone |
| **Quote replies** | Long-press → Quote, so answers stay attached to the right message |
| **Sends files** | Through WeCom's share sheet: works by chat name, days later |
| **Logic lives on your server** | The phone only reads and sends; change behaviour without reinstalling |
| **Doesn't lose messages** | Phone-side outbox survives network loss; server deduplicates |
| **Tells you when it breaks** | Phone offline, reply not sent, customer needs a human → your internal group |

**Built on Android's official Accessibility API**: no root, no hooking, WeCom is not modified.
**Deliberately not included:** mass messaging, auto-adding contacts, auto-creating groups. Those are
spam tools and the main reason accounts get banned. SpareDroid answers when it is asked, nothing more.

## Quick start

You need a spare Android phone (8.0+, not HarmonyOS), a **dedicated** WeCom member account for the bot,
and a server that runs Docker.

```bash
git clone https://github.com/Tonieeie/sparedroid && cd sparedroid
cp .env.example .env        # set SPAREDROID_TOKEN, BOT_NAME, CHATS, DOMAIN
docker compose up -d        # includes Caddy with automatic HTTPS
docker compose exec sparedroid sparedroid config   # prints one line for the phone
```

On the phone: install WeCom (or WeChat) and log in as the bot; install the APK from
[Releases](https://github.com/Tonieeie/sparedroid/releases); grant **notification access**,
**accessibility**, and **no battery restrictions**; copy the config line and tap
「从剪贴板导入配置」 (import from clipboard). For WeChat 8.0.52+, also enable Android's
system **Select to Speak** in **Settings → Accessibility** so WeChat exposes its full UI
tree instead of an empty shell (`chat_not_opened`). Details: [docs/phone-setup.md](docs/phone-setup.md).

Then say `@bot hello` in your test group.

## Ready-made handlers

| Set `SPAREDROID_HANDLER=` | |
|---|---|
| `examples.echo:handle` | Echo, to test the loop |
| `examples.keyword_faq:handle` | FAQ from a JSON file. No AI, no cost |
| `examples.claude_qa:handle` | AI customer service with Claude, grounded in your knowledge file; hands off to a human when unsure |
| `examples.order_intake:handle` | Formatted orders → validated → CSV → quote-reply the result later |
| `examples.auto_reply` | Any chat app with a Reply button: keyword answers + out-of-hours away message |
| `examples.ai_auto_reply` | Any chat app with a Reply button: Claude answers private messages, hands off when unsure |

## Write your own logic

```python
from sparedroid import Message, Reply

def handle(msg: Message, bot) -> str | Reply | None:
    if "price" in msg.body:
        return "Prices: https://example.com/pricing"
    if msg.body.startswith("#ticket"):
        return Reply(f"Ticket {create_ticket(msg.body)} created", quote=True)
    return None   # stay quiet
```

Later, from anywhere: `bot.reply(msg_id, text, quote=True)`, `bot.send_file(chat, path, caption=...)`,
`bot.alert(text)` - or the CLI: `sparedroid reply <id> "..." --quote`.

## Beyond chat (0.2.0)

```python
def on_notification(n, bot): ...   # any notification from an allow-listed app
def on_tick(bot):                  # every ~30 s
    bot.run([{"do": "launch", "package": "com.example.shop"}, {"do": "tap", "text": "Stats"},
             {"do": "read"}, {"do": "home"}], tag="sales")
def on_screen(screen, bot): ...    # screen.texts = everything that was on screen
```

![Any app](docs/media/demo-any.gif)

Examples: `examples.notify_forward` (notifications → webhook), `examples.screen_watch` (read a number
on a schedule, alert on change). Set `SPAREDROID_APPS` to the package names the phone may touch;
everything else is invisible to it. The generic steps are new and not yet verified on a real device;
the WeCom chat flow is. The Chinese README has the full requirements and setup tables.

## Auto-reply in any chat app (0.6.0 server, 0.5.0 app)

The phone reads a new-message notification and answers through the notification's own reply box:
no unlocking, no opening the app. Works with apps whose notifications have a Reply button
(WhatsApp, Telegram, Signal, Messenger, Google Messages, LINE, Slack, ...); WeChat's Android
notifications have none and are skipped.

```bash
SPAREDROID_APPS=com.whatsapp,org.telegram.messenger,com.google.android.apps.messaging
SPAREDROID_HANDLER=examples.auto_reply        # keyword answers + an out-of-hours "I'll get back to you"
SPAREDROID_HANDLER=examples.ai_auto_reply     # or: Claude answers from your knowledge file
```

```python
def on_notification(n, bot):
    if n.can_quick_reply and not n.from_me and "opening hours" in n.latest.lower():
        bot.quick_reply(n, "We're open 9:00-18:00, Monday to Friday.")
```

The examples guard against the usual auto-reply accidents: they never answer your own (echoed)
messages, answer each message once, send the same answer to the same person at most every
10 minutes (so two bots can't loop), skip group chats by default, and SpareDroid's rate limits
still apply. `ai_auto_reply` sends nothing and alerts your team when the answer isn't in your
knowledge file. New in this release and **not yet verified on a real device**.

## MCP: let an AI assistant use the phone

```bash
pip install "sparedroid[mcp]"
claude mcp add sparedroid -e SPAREDROID_HOME=/path/to/sparedroid -- sparedroid mcp
```

Tools: look (`phone_status`, `read_screen`, `screenshot`, `recent_notifications`, `recent_mentions`,
`wait_for_text`), act (`tap`, `type_text`, `scroll`, `long_press`, `swipe`, `press_back`, `go_home`,
`tap_notification_button`, `run_steps` for up to 20 steps in one round trip) and send (`reply_to_message`,
`send_message`, `send_image`, `send_file`), each with MCP read-only / destructive hints. `phone_status` lists
current problems with the fix for each and explains the last app restart (crash, system kill, reboot).
Resources `sparedroid://status` and `sparedroid://notifications`; prompts `check_phone` and `answer_mentions`.
The app and chat allow-lists and rate limits still apply; `SPAREDROID_MCP_READONLY=true` makes it look-only.
Works over SSH or `docker compose exec -T` because it is plain stdio. See [docs/mcp.md](docs/mcp.md) (Chinese).

## Claude Code plugin and skill

`skills/sparedroid` teaches Claude Code to set SpareDroid up with you, write handlers and troubleshoot
("my phone bot doesn't answer in the group"). The repository is also a Claude Code plugin marketplace that
installs the skill and the MCP server together (it asks for your SpareDroid directory; read-only by default):

```bash
claude plugin marketplace add Tonieeie/sparedroid
claude plugin install sparedroid@sparedroid
```

Skill only: `cp -r skills/sparedroid ~/.claude/skills/` (or into a project's `.claude/skills/`).

## Risks

This is unofficial automation; WeCom may restrict the account. Use a dedicated account, keep the default
rate limits, start with one or two groups. The phone must stay plugged in with the lock screen set to None; a persistent "SpareDroid running" notification keeps it from being stopped while the screen is off, and by default it waits on its own page with the screen dimmed (standby), because some phones kill background apps at night and switch their accessibility service off with them. See [docs/phone-setup.md](docs/phone-setup.md).

## License

[MIT](LICENSE). WeCom is a trademark of Tencent; this project is not affiliated with Tencent.
