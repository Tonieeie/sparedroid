package io.github.tonieeie.sparedroid

/** 一个候选窗口。[hasContent] 要走一遍控件树，所以用到时才算 —— 没列出的应用连看都不看。 */
class WindowCandidate<T>(val id: Int, val pkg: String?, val root: T, hasContent: () -> Boolean) {
    val hasContent: Boolean by lazy(LazyThreadSafetyMode.NONE, hasContent)
}

/**
 * 决定读 / 点哪个窗口。纯函数，不碰界面，方便单独测。返回 null = 停手。
 *
 * 1. 前台窗口必须属于受控应用，否则停手。哪怕受控应用就在旁边（分屏）或下面（被别的应用的弹窗盖住）也不行：
 *    坐标点击、滑动、截图作用于整块屏幕，会碰到、拍到没列出的应用。
 * 2. 前台窗口有内容就用它。
 * 3. 前台窗口是空壳（新版安卓 / 微信上，读到的可能只剩几个空的布局节点）时，才去找**同一个应用**的其它窗口：
 *    先认同一个窗口的另一份控件树，再认唯一一个有内容的窗口。
 * 4. 有好几个分不清时不猜，仍返回空壳：后面认不出标题和输入框，自然会停下来。
 */
fun <T> pickWindow(
    active: WindowCandidate<T>?,
    allowed: Set<String>,
    others: () -> List<WindowCandidate<T>>,
): T? {
    if (active == null || active.pkg == null || active.pkg !in allowed) return null
    if (active.hasContent) return active.root
    val filled = others().filter { it.pkg == active.pkg && it.hasContent }
    val pick = filled.firstOrNull { it.id == active.id } ?: filled.singleOrNull() ?: active
    return pick.root
}
