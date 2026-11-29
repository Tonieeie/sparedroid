package io.github.tonieeie.sparedroid

import android.content.ComponentName
import android.content.Context
import android.provider.Settings
import android.service.notification.NotificationListenerService
import org.json.JSONArray
import org.json.JSONObject
import java.net.URLEncoder

/**
 * 唯一和服务器说话的线程，循环做三件事：
 *   1. 把发件箱里的事件分批 POST 到 {endpoint}/events，服务器回 2xx 才删本地
 *   2. 每分钟 POST 一次 {endpoint}/heartbeat
 *   3. GET {endpoint}/commands 取服务器要手机做的事（发消息、抓会话），交给 [CommandRunner]
 *
 * 网络错误一律退避重试（2s → 最长 60s），从不放弃，也不丢数据。
 */
object Uploader {
    private const val BATCH = 50
    private const val HEARTBEAT_EVERY_MS = 60_000L
    private const val IDLE_POLL_MS = 3_000L
    private const val MAX_BACKOFF_MS = 60_000L

    private val lock = Object()
    @Volatile private var started = false
    private lateinit var appCtx: Context

    /** 最近处理过的指令 id。服务器可能在手机回报结果前重复下发同一条，不能发两遍。 */
    private val seenCommands = object : LinkedHashMap<String, Boolean>(64, 0.75f, false) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, Boolean>?) = size > 500
    }

    fun start(ctx: Context) {
        synchronized(lock) {
            if (started) return
            started = true
            appCtx = ctx.applicationContext
        }
        Thread(::loop, "uploader").apply { isDaemon = true }.start()
    }

    /** 新事件入队时叫醒，不用等满一个轮询周期。 */
    fun wake() = synchronized(lock) { lock.notifyAll() }

    private fun loop() {
        val cfg = Config(appCtx)
        val queue = EventQueue.get(appCtx)
        var backoff = 0L
        var lastHeartbeat = 0L

        while (true) {
            try {
                if (!cfg.isConfigured) {
                    sleep(5_000); continue
                }
                val base = cfg.endpoint
                val token = cfg.token

                val now = System.currentTimeMillis()
                if (now - lastHeartbeat >= HEARTBEAT_EVERY_MS) {
                    sendHeartbeat(base, token, cfg, queue)
                    lastHeartbeat = now
                }

                var drained = false
                while (true) {
                    val batch = queue.peek(BATCH)
                    if (batch.isEmpty()) break
                    val body = JSONObject().put("events", JSONArray(batch.map { it.second }))
                    val r = Http.postJson("$base/events", token, body.toString())
                    if (!r.ok) throw RuntimeException("上传事件失败 HTTP ${r.code}: ${r.body.take(200)}")
                    queue.delete(batch.map { it.first })
                    Status.lastUploadOkAt = System.currentTimeMillis()
                    drained = true
                }

                pollCommands(base, token, cfg)

                backoff = 0L
                if (!drained) sleep(IDLE_POLL_MS)
            } catch (e: Throwable) {
                Status.error("${e.javaClass.simpleName}: ${e.message}")
                backoff = if (backoff == 0L) 2_000L else (backoff * 2).coerceAtMost(MAX_BACKOFF_MS)
                sleep(backoff)
            }
        }
    }

    /**
     * 已授权通知使用权、系统却没绑定监听服务 —— 不少手机装完 App 或被杀后会这样，
     * 表现是"权限是开的，但一条通知都收不到"，而且不报任何错。每次心跳前检查一次，
     * 发现没连上就请系统重新绑定。
     */
    private var rebindTries = 0
    private var lastToggleAt = 0L

    private fun ensureListenerBound() {
        if (Status.listenerConnected) {
            rebindTries = 0
            return
        }
        val cn = ComponentName(appCtx, AppNotificationListener::class.java)
        val enabled = Settings.Secure.getString(appCtx.contentResolver, "enabled_notification_listeners")
            ?.split(":")?.any { it == cn.flattenToString() } == true
        if (!enabled) return
        rebindTries++
        runCatching { NotificationListenerService.requestRebind(cn) }
            .onFailure { Status.error("请求重新绑定通知监听失败：${it.message}") }
        // 有的手机上 requestRebind 不管用（真机上授权开着却连续 21 小时没连上，只能手动关开一次）。
        // 请求两次还没连上，就自己把监听组件关掉再打开 —— 等于替人做了那一次"关开"，系统会重新绑定。
        // 十分钟最多做一次，免得来回抖。
        val now = System.currentTimeMillis()
        if (rebindTries >= 2 && now - lastToggleAt > 10 * 60_000) {
            lastToggleAt = now
            runCatching {
                val pm = appCtx.packageManager
                pm.setComponentEnabledSetting(
                    cn, android.content.pm.PackageManager.COMPONENT_ENABLED_STATE_DISABLED,
                    android.content.pm.PackageManager.DONT_KILL_APP
                )
                pm.setComponentEnabledSetting(
                    cn, android.content.pm.PackageManager.COMPONENT_ENABLED_STATE_ENABLED,
                    android.content.pm.PackageManager.DONT_KILL_APP
                )
            }.onFailure { Status.error("强制重连通知监听失败：${it.message}") }
        }
    }

    private var screenOffBeats = 0

    /**
     * 前台待命开着、待命页面却没在显示（比如有人按了电源键），而且屏幕连续两次心跳都是黑的：
     * 把待命页面拉回来（顺便点亮屏幕）。屏幕亮着时不动 —— 可能有人正在用这台手机。
     */
    private fun ensureStandby(cfg: Config) {
        val pm = appCtx.getSystemService(Context.POWER_SERVICE) as android.os.PowerManager
        if (!cfg.standby || Status.standbyVisible || CommandRunner.busy || pm.isInteractive) {
            screenOffBeats = 0
            return
        }
        if (++screenOffBeats >= 2) {
            screenOffBeats = 0
            BotAccessibilityService.instance?.backToStandby()
        }
    }

    private fun sendHeartbeat(base: String, token: String, cfg: Config, queue: EventQueue) {
        ensureListenerBound()
        runCatching { ensureStandby(cfg) }
        val body = Status.toJson(queue.count()).apply {
            put("device_id", cfg.deviceId)
            put("sent_at", System.currentTimeMillis())
            put("dump_mode", cfg.dumpMode)
            // 屏幕和锁屏状态：动作失败时一眼看出是不是锁屏了
            val pm = appCtx.getSystemService(Context.POWER_SERVICE) as android.os.PowerManager
            val km = appCtx.getSystemService(Context.KEYGUARD_SERVICE) as android.app.KeyguardManager
            put("screen_on", pm.isInteractive)
            put("keyguard_locked", km.isKeyguardLocked)
            // 电量：手机要长期插电，拔了线或者电快没了要有人知道
            val bat = appCtx.registerReceiver(null, android.content.IntentFilter(android.content.Intent.ACTION_BATTERY_CHANGED))
            if (bat != null) {
                val level = bat.getIntExtra(android.os.BatteryManager.EXTRA_LEVEL, -1)
                val scale = bat.getIntExtra(android.os.BatteryManager.EXTRA_SCALE, 100)
                if (level >= 0 && scale > 0) put("battery_level", level * 100 / scale)
                put("plugged", bat.getIntExtra(android.os.BatteryManager.EXTRA_PLUGGED, 0) != 0)
            }
            put("features", org.json.JSONArray(cfg.features.sorted()))
            put("sdk", android.os.Build.VERSION.SDK_INT)
            put("device", Diagnostics.deviceInfo())
            // 系统设置里的开关本身是否开着（和"连没连上"是两回事：关了要人去重新打开）
            val sw = Diagnostics.switches(appCtx)
            for (k in sw.keys()) put(k, sw.get(k))
        }
        val r = Http.postJson("$base/heartbeat", token, body.toString())
        if (!r.ok) throw RuntimeException("心跳失败 HTTP ${r.code}")
        Status.lastHeartbeatOkAt = System.currentTimeMillis()
        Diagnostics.markAlive(appCtx)
    }

    private fun pollCommands(base: String, token: String, cfg: Config) {
        val dev = URLEncoder.encode(cfg.deviceId, "UTF-8")
        val r = Http.get("$base/commands?device_id=$dev", token)
        if (!r.ok) throw RuntimeException("取指令失败 HTTP ${r.code}")
        if (r.body.isBlank()) return
        val arr = JSONObject(r.body).optJSONArray("commands") ?: return
        for (i in 0 until arr.length()) {
            val cmd = arr.getJSONObject(i)
            val id = cmd.optString("id")
            if (id.isEmpty()) continue
            synchronized(seenCommands) {
                if (seenCommands.containsKey(id)) return@synchronized null
                seenCommands[id] = true
                id
            } ?: continue
            CommandRunner.submit(appCtx, cmd)
        }
    }

    private fun sleep(ms: Long) = synchronized(lock) { lock.wait(ms) }
}
