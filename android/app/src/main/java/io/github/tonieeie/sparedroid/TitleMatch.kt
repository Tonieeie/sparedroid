package io.github.tonieeie.sparedroid

/** 标题被截短后，剩下的开头至少这么多个字才认；太短的开头容易认错同前缀的群。 */
const val MIN_TITLE_PREFIX = 8

private val MEMBER_COUNT = Regex("""\s*[(（]\d+[)）]$""")
private val TRAILING_ELLIPSIS = Regex("""[….。\s]+$""")

/**
 * 聊天界面标题栏的一行字是不是会话 [chat]。纯函数，不碰界面，方便单独测。
 *
 * - 完全相同，或 "会话名(8)" / "会话名（8）" 这种带成员数的，直接算对上。
 * - 企业微信会把太长的群名截短再显示，例如群「示例城市周末徒步活动报名群」
 *   标题只显示「示例城市周末徒步活动报(21)」。去掉末尾成员数和省略号后，
 *   剩下的若至少 [MIN_TITLE_PREFIX] 个字、比会话名短、且是会话名的开头，也算对上。
 *
 * 分享面板里挑聊天时不用这个，仍然要求完全一致：发错群比发不出去更糟。
 */
fun titleNameMatches(title: String, chat: String): Boolean {
    val t = title.trim()
    if (chat.isEmpty() || t.isEmpty()) return false
    if (t == chat || t.startsWith("$chat(") || t.startsWith("$chat（")) return true
    val stem = t.replace(MEMBER_COUNT, "").replace(TRAILING_ELLIPSIS, "")
    return stem.length >= MIN_TITLE_PREFIX && stem.length < chat.length && chat.startsWith(stem)
}

/**
 * 标题没有文字、只有无障碍描述时用。描述里什么都可能有（按钮名、头像说明），
 * 所以只认完全一致（可带成员数），不认截短的开头。
 */
fun titleDescriptionMatches(desc: String, chat: String): Boolean =
    chat.isNotEmpty() && (desc.trim() == chat || desc.trim().replace(MEMBER_COUNT, "") == chat)
