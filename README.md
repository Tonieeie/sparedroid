<div align="center">

# SpareDroid

**企业微信 / 微信自动化客服方案：一台旧安卓手机，就是你的群聊机器人**

群里有人 @ 它，它读消息、交给你的逻辑（或 Claude AI）想好怎么回，再替你发出去。
**企业微信外部群**（官方机器人进不去的、有客户在的群）和**微信群**都能用，
接单、报价、答疑、出单后发文件，全写在你自己服务器上的几行 Python 里。

| | 状态 |
|---|---|
| **企业微信**（`com.tencent.wework`） | ✅ 主打用例，真机长期运行：@ 识别、读消息、回复、引用回复、发文件 |
| **微信**（`com.tencent.mm`） | 🧪 实验性：和企业微信同一套流程（点通知进群 → 输入 → 点「发送」），**尚未真机验证**。个人微信对自动化管得更严，请务必用小号试 |
| WhatsApp / Telegram / 短信 … | 读到消息就自动回复（用通知的回复框），见[用例画廊](#用例画廊) |

背后的能力是通用的：**听通知、读屏幕、替你点和输入**，所以也能把其它没有接口的应用接进你的系统。

[English](README.en.md) · [需要准备什么](#你需要准备什么) · [安装](#安装) · [功能开关](#功能开关) · [写你自己的逻辑](#写你自己的逻辑) · [接入 AI 助手（MCP）](docs/mcp.md) · [Claude Code Skill](#让-claude-code-带你配置skill) · [用例画廊](#用例画廊) · [常见问题](docs/faq.md)

![CI](https://github.com/Tonieeie/sparedroid/actions/workflows/ci.yml/badge.svg)
![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Android](https://img.shields.io/badge/android-8.0%2B-green)

</div>

![SpareDroid](docs/media/hero.png)

## 它是什么

手机只会三件事，而且只对你点名的应用做：

| 手机做的事 | 靠什么 | 举例 |
|---|---|---|
| **听** | 安卓通知监听 | 群里有人 @ 机器人；店铺应用弹出「新订单」 |
| **读** | 安卓无障碍服务 | 读出聊天界面的整条消息；读出应用里「今日订单 13」 |
| **做** | 安卓无障碍服务 | 打开会话、输入、点发送、引用回复、分享文件、点任意按钮 |

你的服务器决定其余的一切：

```python
def handle(msg, bot):            # 有人在群里 @ 机器人
    return "收到～"

def on_notification(n, bot):     # 受控应用来了任何通知
    ...

def on_screen(screen, bot):      # 你让手机读的屏幕，读回来了
    ...
```

![架构](docs/architecture.svg)

**不 root、不 hook、不改任何应用**，用的是安卓官方给读屏软件准备的接口，代码全部开源可审计。
手机只和你自己的服务器通信。

## 你需要准备什么

### 一台安卓手机

| 项目 | 要求 | 说明 |
|---|---|---|
| 系统 | **Android 8.0 及以上**，推荐 11+ | 8/9 能用，但后台保活差一些 |
| 鸿蒙 | **不支持** HarmonyOS | 无障碍行为不同，未适配 |
| 是否 root | 不需要 | |
| 性能 | 没要求 | 几年前的千元机就够；App 本身不到 1 MB |
| 屏幕 | 默认停在 SpareDroid 页面**亮屏待命**（自动调到最暗）；**锁屏方式设为「无」** | 待在前台，夜里才不会被系统杀掉；设了密码或滑动解锁就解不开，动作会失败 |
| 供电 | **一直插着充电器** | |
| 网络 | 稳定的 WiFi（或流量） | 断网期间的消息会存在手机上，恢复后补传 |
| 用途 | **专用**，别用主力机 | 它会自己打开应用、点来点去 |

iPhone 不行（iOS 不允许应用读取其它应用的界面）。云手机 / 模拟器可以试，但聊天类应用容易识别出来。

### 手机上要开的权限

| 权限 | 用来做什么 | 不开会怎样 |
|---|---|---|
| **通知使用权** | 听受控应用的通知 | 完全收不到消息 |
| **无障碍服务** | 读屏幕、点击、输入 | 只能听，不能读整条消息、不能回复 |
| **忽略电池优化** + 自启动 / 后台运行 | 不被系统杀掉 | 跑几小时后静默掉线 |
| **通知**（Android 13+） | 显示常驻的「SpareDroid 运行中」 | 照样运行，只是看不到那条通知 |
| 锁屏方式设为 **「无」** | 自动亮屏后能直接操作 | 停在锁屏界面，动作失败（`screen_locked`） |
| 联网 | 和你的服务器通信 | — |

App 不申请定位、通讯录、短信、相机、麦克风、存储权限。

### 要操作的应用和账号

- 把要操作的应用装在这台手机上并登录。**只有你在配置里列出包名的应用**，手机才会听、读、点；没列的一律不碰。
- 做聊天机器人时，用一个**专用账号**（企业微信就是一个专用的员工账号；微信用一个小号）。同一账号通常只能一台手机登录，而且自动化有被限制的风险，别用自己的号。
- **用微信**：在配置里把 `SPAREDROID_APPS` 写成 `com.tencent.mm`（两个都用就写 `com.tencent.wework,com.tencent.mm`）。机器人会记住每个群在哪个应用里，回复和发文件都进对应的应用；发文件只会选「发送给朋友」，**绝不会选朋友圈或收藏**。新版微信（8.0.52+）需要在手机 **系统设置 → 无障碍** 中同时开启系统自带的 **随选朗读（Select to Speak）** 以恢复完整无障碍控件树，详见 [docs/phone-setup.md](docs/phone-setup.md)。
- 关掉该应用的**自动更新**，界面大改版后可能需要适配。

### 一台服务器

| 项目 | 要求 |
|---|---|
| 系统 | 任何能跑 Docker 或 Python 3.10+ 的机器（1 核 512 MB 足够） |
| 网络 | 手机要能访问到它。公网部署**必须用 HTTPS**；自带的 docker-compose 用 Caddy 自动申请证书，需要一个域名和 80/443 端口 |
| 只想先试试 | 手机和电脑连同一个 WiFi，直接用 `http://电脑IP:8788` 也行 |
| AI 用例 | 还需要一个 Claude API key |

### 已验证和未验证

| | 状态 |
|---|---|
| 企业微信：识别 @、读消息、回复、引用回复、发文件 | ✅ 真机验证（2026-11，一台安卓机） |
| 微信：同一套 @、读消息、回复、引用回复、发文件 | 🧪 0.5.1 新增，通过编译和单元测试，**尚未真机验证**；欢迎反馈 |
| 任意应用的通知转发 | ⚠️ 代码与测试完成，真机上只验证过企业微信的通知 |
| 任意应用的 `bot.run` 通用动作（打开 / 读屏 / 点击 / 输入 / 滚动） | ⚠️ 0.2.0 新增，通过编译和单元测试，**尚未真机验证** |
| MCP 服务（`sparedroid mcp`） | ✅ 端到端测试（真实 MCP 客户端 + 模拟手机）；依赖的通用动作同上，未真机验证 |
| 0.3.0 新功能：截图、通知快捷回复、发图片、长按 / 滑动 / 等文字、电量上报 | ⚠️ 通过编译和单元测试，**尚未真机验证**；快捷回复取决于应用的通知有没有「回复」按钮 |
| 手机 App 0.4.0：崩溃记录与退出原因上报、系统开关状态、回调防崩 | ⚠️ 通过编译和单元测试，**尚未真机验证** |
| 手机 App 0.4.2：群名太长、标题被截短的群也能认出来（去掉成员数后至少 8 个字的开头）；心跳版本号取自构建配置 | ⚠️ 通过编译，标题截短的修复**尚未在这一版真机验证**；发文件选聊天仍要求名字完全一致 |
| 其它聊天应用的发消息 / 引用 | ⚠️ 需要设置按钮文字（`SPAREDROID_SEND_LABEL` 等），未验证 |
| 手机 App 0.5.0 + 服务器 0.6.0：任意聊天应用里自动回复（`bot.quick_reply`、`examples.auto_reply`、`examples.ai_auto_reply`）；不同应用里同名的会话分开记 | ⚠️ 通过编译和单元测试，**尚未真机验证**；只能回通知上带「回复」按钮的应用 |

欢迎用 [兼容性反馈](https://github.com/Tonieeie/sparedroid/issues/new/choose) 告诉我们你的机型和应用。

## 安装

### 1. 服务器

```bash
git clone https://github.com/Tonieeie/sparedroid && cd sparedroid
cp .env.example .env
```

编辑 `.env`，至少填这几项：

| 变量 | 填什么 |
|---|---|
| `SPAREDROID_TOKEN` | 手机和服务器之间的口令，至少 24 位。生成：`python -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `SPAREDROID_APPS` | 受控应用的包名，逗号分隔。默认 `com.tencent.wework`（企业微信） |
| `SPAREDROID_HANDLER` | 用哪段逻辑。先用 `examples.echo:handle` 测通 |
| `SPAREDROID_BOT_NAME` | （聊天机器人）机器人在群里显示的名字，必须一字不差 |
| `SPAREDROID_CHATS` | （聊天机器人）在哪些群里工作，`|` 分隔；`*` 表示所有群 |
| `SPAREDROID_DOMAIN` / `SPAREDROID_PUBLIC_URL` | 你的域名，如 `bot.example.com` / `https://bot.example.com` |
| `SPAREDROID_ALERT_WEBHOOK` | （强烈建议）一个内部群机器人的 webhook，手机掉线、消息没发出去时通知你 |

```bash
docker compose up -d
docker compose exec sparedroid sparedroid config    # 打印一行配置，手机上要用
```

不用 Docker：`pip install ./server && sparedroid serve`，自己配反向代理和 HTTPS。

> 怎么查应用的包名：应用商店网页版链接里的 `id=` 后面那串；或者手机上装一个「包名查看器」。
> 常见的：企业微信 `com.tencent.wework`。

### 2. 手机

1. 安装并登录要操作的应用（做企业微信机器人：登录机器人账号，把它拉进一个测试群）。
2. 安装 SpareDroid：从 [Releases](https://github.com/Tonieeie/sparedroid/releases) 下载 APK，或自己编译（`cd android && ./gradlew assembleDebug`，需要 JDK 17）。
3. 打开 SpareDroid，依次点三个按钮：**① 通知使用权**、**② 无障碍**、**③ 关闭省电限制**。
4. 系统设置里允许它**自启动 / 后台运行**；锁屏方式设为「无」。
   通知栏会一直有一条「SpareDroid 运行中」，**别划掉**：它让 App 熄屏后不被系统停掉。
   平时让手机停在 SpareDroid 的页面上（「前台待命」，默认开，一分钟后自动调到最暗）：有的手机夜里会杀后台、
   顺手关掉无障碍，待在前台就不会。详见 [docs/phone-setup.md](docs/phone-setup.md)。
5. 把服务器打印的那行配置发到手机上（比如用微信文件传输助手），复制，点 **「从剪贴板导入配置」**。
6. 状态面板出现四个 ✅、「最近心跳成功」有时间，就连上了。

每一步的截图级说明和各品牌手机的差异见 [docs/phone-setup.md](docs/phone-setup.md)。

### 3. 试一下

在测试群里发 `@机器人 你好`，几秒后它回 `@你 收到：你好`。
服务器上 `sparedroid status` 能看到手机心跳，`sparedroid messages` 能看到收到的消息。

## 功能开关

每项功能都可以单独打开或关闭，**手机设置页和服务器 `SPAREDROID_FEATURES` 两边都开着才生效**：
服务器不会发出关掉的指令，手机收到关掉的指令也会拒绝（`feature_disabled`）。

| 功能 | 开关名 | 默认 | 说明 |
|---|---|---|---|
| 回复文字 | `reply` | 开 | 在会话里发文字 |
| 引用回复 | `quote` | 开 | 长按原消息 → 引用后回复 |
| 通知快捷回复 | `quick_reply` | 开 | 通知上有「回复」按钮时直接用它回，**不用亮屏、不用打开应用**；没有就自动改走界面操作 |
| 发文件 | `files` | 开 | 「分享 → 选会话」，几天后也能发 |
| 发图片 | `images` | 开 | 同上，在聊天里显示为图片 |
| 读屏 | `read` | 开 | 读出受控应用屏幕上的文字；等某段文字出现 |
| 操作应用 | `control` | 开 | 打开应用、点击、输入、滚动、长按、滑动、点通知上的按钮 |
| 截图 | `screenshot` | **关** | 截受控应用的画面传给服务器（Android 11+）。画面里可能有隐私，需要时再开 |
| 自动亮屏 | `wake_screen` | 开 | 动界面前点亮屏幕，做完让它按系统设置自己熄灭（锁屏方式要设为「无」） |
| 电量告警 | `battery_alerts` | 开 | 手机拔了电源、电量低于 20% 时通知你（仅服务器） |

```bash
SPAREDROID_FEATURES=default                      # 上表的默认值
SPAREDROID_FEATURES=default,screenshot,-quote    # 在默认基础上加截图、去掉引用
SPAREDROID_FEATURES=read,reply                   # 只要这两项
```

手机上在 App 设置页的「功能开关」里勾选；从服务器导入配置时会一并带过去。

## 写你自己的逻辑

在一个 Python 文件里写下面任意几个函数，把 `SPAREDROID_HANDLER` 指向它（如 `my_handler:handle`）。

| 你写的函数 | 什么时候被调用 |
|---|---|
| `handle(msg, bot)` | 聊天里有人 @ 机器人。返回文字就是回复，返回 `None` 不回 |
| `on_notification(n, bot)` | 受控应用来了**任何**通知（不限聊天） |
| `on_screen(screen, bot)` | 你用 `bot.run([...])` 让手机做的事做完了，屏幕文字读回来了 |
| `on_tick(bot)` | 大约每 30 秒一次，用来做定时任务 |

| 你能让手机做的 | |
|---|---|
| `return "文字"` / `return Reply(text, quote=True)` | 回复 / 引用原消息回复 |
| `bot.reply(msg_id, text, quote=True)` | 以后再回某条消息（比如订单处理完） |
| `bot.send(chat, text)` | 往某个会话发一句话 |
| `bot.quick_reply(n, text)` | 用通知自带的「回复」框回这个会话（任何有回复按钮的应用；不亮屏、不开应用，没有回复框就失败，不会去点界面） |
| `bot.send_file(chat, path, caption=...)` | 把文件发到某个会话 |
| `bot.send_image(chat, path, caption=...)` | 把图片发到某个会话（显示为图片） |
| `bot.run(steps, tag=...)` | 在任意受控应用里执行一串通用动作（见下表） |
| `bot.alert(text)` | 通知你的团队 |

`bot.run` 的动作：

| 动作 | 作用 |
|---|---|
| `{"do": "launch", "package": "com.x"}` | 打开应用 |
| `{"do": "read"}` | 读出当前屏幕的全部文字 |
| `{"do": "tap", "text": "确定"}` | 点文字为「确定」的控件（加 `"contains": true` 则包含即可；也可用 `"x"`/`"y"` 点坐标） |
| `{"do": "input", "text": "..."}` | 往输入框填字 |
| `{"do": "scroll", "direction": "down"}` | 滚动 |
| `{"do": "back"}` / `{"do": "home"}` / `{"do": "wait", "ms": 800}` | 返回 / 回桌面 / 等一下 |
| `{"do": "long_press", "text": "..."}` | 长按（打开菜单） |
| `{"do": "swipe", "x1": .., "y1": .., "x2": .., "y2": .., "ms": 300}` | 滑动 |
| `{"do": "wait_for", "text": "已发送", "timeout_ms": 8000}` | 等某段文字出现 |
| `{"do": "screenshot"}` | 截图（需打开 `screenshot`），结果在 `screen.screenshot`（本地 JPEG 路径） |
| `{"do": "notify_action", "chat": "...", "action": "标为已读"}` | 点某个会话最新通知上的按钮，不用开屏 |

```python
# 例：每 10 分钟打开店铺应用，读「今日订单」
def on_tick(bot):
    bot.run([{"do": "launch", "package": "com.example.shop"},
             {"do": "tap", "text": "数据"},
             {"do": "read"}, {"do": "home"}], tag="sales")

def on_screen(screen, bot):
    if screen.tag == "sales" and screen.ok:
        print(screen.texts)          # ['今日订单', '13', '今日营业额', '¥3,668', ...]
```

命令行也能直接用：`sparedroid messages`、`sparedroid reply <id> "…" --quote`、`sparedroid send-file <会话> <文件>`。

## 让 AI 助手直接用这台手机（MCP）

不想写代码？SpareDroid 自带 MCP 服务，Claude Code、Claude Desktop、Cursor 接上就能「看屏幕、点按钮、读群消息、回复」：

```bash
pip install "sparedroid[mcp]"
claude mcp add sparedroid -e SPAREDROID_HOME=/path/to/sparedroid -- sparedroid mcp
```

```text
你：    看一下小店管家里今天的订单数
Claude：（read_screen）今日订单 13 单，营业额 ¥3,668，待发货 4 单。
```

应用白名单、会话白名单、频率限制照样生效；`SPAREDROID_MCP_READONLY=true` 可以让 AI 只看不动。
`phone_status` 会直接告诉 AI 手机哪里出了问题、该怎么修；多步操作可以用 `run_steps` 一次做完。
工具列表、远程用法和安全说明见 [docs/mcp.md](docs/mcp.md)。

## 让 Claude Code 带你配置（Skill）

仓库自带一个 Claude Code Skill（`skills/sparedroid`）。装上之后，你直接跟 Claude 说
「帮我把旧手机配成企业微信群机器人」或「群里 @ 机器人没反应」，它会按步骤带你部署、写逻辑、排查问题。

推荐当插件装，Skill 和 MCP 服务一起装好：

```bash
claude plugin marketplace add Tonieeie/sparedroid
claude plugin install sparedroid@sparedroid
```

只要 Skill 的话，复制过去：

```bash
# macOS / Linux
cp -r skills/sparedroid ~/.claude/skills/
# Windows PowerShell
Copy-Item -Recurse skills\sparedroid $HOME\.claude\skills\
```

只想在某个项目里用：复制到那个项目的 `.claude/skills/` 下即可。

| 形态 | 适合谁 |
|---|---|
| **项目本身** | 自己部署、自己写 Python 逻辑 |
| **MCP 服务** | 让 AI 助手直接操作手机，不写代码 |
| **Skill** | 让 Claude Code 带你完成部署、写 handler、排查故障 |
| **Claude Code 插件** | Skill + MCP 服务一次装好 |

## 安全边界

- **应用白名单**：手机只听、只读、只点 `SPAREDROID_APPS` 里列出的应用。没列出的（银行、支付、私人聊天）它看不到也不会碰。别把你不愿意把屏幕内容交给服务器的应用列进去。
- **只用在你自己的手机和账号上。** 这是把你自己的设备自动化，不是读别人手机的工具；App 有常驻状态面板，不隐藏自己。
- **聊天场景只在被 @ 时回应**，自带频率限制。刻意不做群发、自动加好友、自动拉群 —— 那是发广告的功能，也是封号的主要原因。
- **认不出界面就停手**，不猜着点；发消息前核对会话名，发完确认发出；不确定的一律报给人，不自动重发。
- 聊天应用可能限制自动化账号，**没有任何方案能保证不封号**。专用账号、保持默认频率、先小范围试。

## 它是怎么工作的

以企业微信群里的一次问答为例：

1. 有人 @ 机器人 → 企业微信弹系统通知 → App 的通知监听拿到它，交给服务器。
2. 通知里的字会被截断，所以服务器让手机**打开那个群、读出整屏文字**，只认触发的那一条。
3. 你的 `handle()` 决定回什么。
4. 服务器排一条指令；手机取走，填字、点发送，确认输入框清空才算成功。

设计原则是**手机越笨越好**：应用改版时，只要手机还能读字和点字，就只改服务器上的 Python。
App 带**侦察模式**，能把任意受控应用的界面结构导出来，适配新应用或新版本时用，见 [docs/adapting.md](docs/adapting.md)。
协议细节见 [docs/protocol.md](docs/protocol.md)。

## 路线图

- [ ] 真机录屏演示；更多机型和应用的兼容性验证
- [ ] 界面定位规则改成服务器下发，适配新版本不用重编译 App
- [x] MCP 服务：让 Claude / Cursor 等 AI 工具直接「看手机屏幕、操作应用」（[docs/mcp.md](docs/mcp.md)）
- [x] Claude Code skill：一步步带你把手机和服务器配好（`skills/sparedroid`）
- [x] 操作前自动点亮屏幕（0.2.1，企业微信回复已真机验证）

欢迎 issue 和 PR。范围之外的功能（群发、批量加人等）见 [CONTRIBUTING.md](CONTRIBUTING.md)。

---

## 用例画廊

每个用例都是 `examples/` 里一个可以直接跑的文件。<sub>动图为示意动画（界面经过简化，不是真实应用截图）。</sub>

### 1. 企业微信 AI 客服

客户在外部群里 @ 机器人提问，Claude **只根据你的知识库**回答；答不了的不硬编，回复「请同事确认」并通知你的团队。

![AI 客服](docs/media/demo-ai.gif)

```bash
SPAREDROID_HANDLER=examples.claude_qa:handle
ANTHROPIC_API_KEY=sk-ant-...
SPAREDROID_KNOWLEDGE=你的知识库.md
```

### 2. 群里格式化接单

客户按模板在群里下单 → 校验字段 → 写进表格 → 回复「收到」。处理完（几小时、几天后）引用原消息回结果，还能把文件发回原来的群。

![接单](docs/media/demo-order.gif)

```bash
SPAREDROID_HANDLER=examples.order_intake:handle
# 处理完之后：
sparedroid reply <消息ID> "张三的订单已完成：https://…" --quote
sparedroid send-file <群名> 报价单_张三.pdf
```

这个项目就是从这个场景里长出来的：渠道在企业微信外部群里发保险订单，原来要人工抄进表格。

### 3. 把没有接口的应用接进你的系统

店铺应用弹了「新订单」→ 转发到团队群。每 10 分钟打开应用、读出「今日订单」→ 数字变了就通知或写表。

![任意应用](docs/media/demo-any.gif)

```bash
SPAREDROID_APPS=com.example.shop
SPAREDROID_HANDLER=examples.notify_forward     # 通知 → webhook
SPAREDROID_HANDLER=examples.screen_watch       # 定时读屏，数值变化时提醒
```

### 4. 任意聊天应用里自动回复（WhatsApp / Telegram / 短信 …）

手机读到新消息的通知，直接用通知上的「回复」框回复，**不用亮屏、不用打开应用**。
WhatsApp、Telegram、Signal、Messenger、Google 短信、LINE、Slack 等通知带「回复」按钮的应用都能用；
微信的安卓通知没有回复框，会自动跳过。

```bash
SPAREDROID_APPS=com.whatsapp,org.telegram.messenger,com.google.android.apps.messaging

# 关键词自动回复 + 非工作时间「稍后回复您」，改 JSON 就能用，不花钱
SPAREDROID_HANDLER=examples.auto_reply
AUTO_REPLY_RULES=examples/auto_reply.example.json

# 或者：让 Claude 按你的资料回答私信，答不了就不回、通知你的团队
SPAREDROID_HANDLER=examples.ai_auto_reply
SPAREDROID_KNOWLEDGE=examples/knowledge.example.md
```

自动回复最常见的事故，例子里都挡住了：
- **不回自己**：回复后应用会更新通知、把你那句也带进来，例子能认出来，不会自己回自己；
- **同一条只回一次**：应用重复弹同一条通知也不会重复回；
- **两个机器人互相回**：同一句关键词回复对同一个人 10 分钟内只发一次，「稍后回复」默认 2 小时一次；
- **默认不在群里自动回复**（`"groups": true` 打开）；SpareDroid 本身的每分钟限流照样生效。

和企业微信一样，请用专用的手机号 / 账号：自动回复是以这个账号的名义发出去的。

### 5. 关键词 FAQ（不用 AI）

改一个 JSON 文件就能用，零成本、回答完全可控。

```bash
SPAREDROID_HANDLER=examples.keyword_faq:handle
```

### 还能做什么

| 想法 | 用到的能力 |
|---|---|
| 物流 / 外卖 / 工单应用的状态变化 → 推到团队群 | `on_notification` |
| 只有 App 没有网页后台的系统，定时抄数据进表格 | `on_tick` + `bot.run` + `on_screen` |
| 群里 @ 机器人「查一下 XX」→ 手机去另一个应用里查 → 回到群里答复 | `handle` + `bot.run` + `bot.reply` |
| 给你的 AI Agent 一部手机：让它看屏幕、点按钮 | `sparedroid mcp`（见 [docs/mcp.md](docs/mcp.md)） |
| 监控某个应用里的排队号、库存、价格 | `examples/screen_watch.py` 改一行正则 |

## License

[MIT](LICENSE)。企业微信是腾讯的商标；本项目与腾讯及任何被操作的应用无关。
