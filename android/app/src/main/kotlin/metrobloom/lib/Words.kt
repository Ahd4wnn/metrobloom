package metrobloom.lib

import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

/** Whole rupees without paise, grouped the Indian way. The same on every phone, whatever its language. */
fun rupees(paise: Long): String {
    val whole = (paise / 100).toString()
    val head = whole.dropLast(3).reversed().chunked(2).joinToString(",").reversed()
    val grouped = if (head.isEmpty()) whole else "$head,${whole.takeLast(3)}"
    return "₹$grouped" + if (paise % 100 == 0L) "" else "." + (paise % 100).toString().padStart(2, '0')
}

fun count(n: Int, one: String) = "$n $one${if (n == 1) "" else "s"}"

/** "+919845012345" as "98450 12345". */
fun phone(p: String) = p.removePrefix("+91").let { if (it.length == 10) "${it.take(5)} ${it.drop(5)}" else p }

// Always the time in India, whatever the phone is set to.
private fun india(iso: String, pattern: String) = OffsetDateTime.parse(iso).atZoneSameInstant(ZoneId.of("Asia/Kolkata")).format(DateTimeFormatter.ofPattern(pattern, Locale.ENGLISH))
fun time(iso: String) = india(iso, "h:mm a").replace(":00", "").lowercase()
fun date(iso: String) = india(iso, "d MMMM")
fun day(iso: String) = india(iso, "EEEE d MMMM")
fun stamp(iso: String) = "${india(iso, "EEE")}, ${time(iso)}"
fun hours(s: Slot) = "${time(s.starts_at)} to ${time(s.ends_at)}"

val Light = mapOf("full_sun" to "Full sun, 4 hours or more", "bright" to "Bright, not direct sun", "low" to "Low to bright")
val Water = mapOf("two_days" to "Every two days", "twice_week" to "Twice a week", "once_week" to "Once a week", "rare" to "Every 2 to 3 weeks")
val Care = mapOf("easy" to "Easy for beginners", "medium" to "Needs some care", "hard" to "For experienced growers")

data class Shortcut(val id: String, val name: String, val note: String)

val Shortcuts = listOf(
    Shortcut("shade", "Little sunlight", "Plants that do not need direct sun"),
    Shortcut("dry", "I forget to water", "Happy with water every 2 to 3 weeks"),
    Shortcut("pets", "Cats or dogs at home", "Plants that are safe if chewed"),
    Shortcut("first", "I've never kept a plant", "Hard to get wrong"),
    Shortcut("budget", "Something under ₹500", "Good plants, small price"),
    Shortcut("tall", "A view to hide", "Plants 90 cm or taller"),
)

/** The size a card shows: the middle one if it can be bought, otherwise the first that can. */
fun pick(sizes: List<Size>): Size? {
    val middle = sizes.getOrNull(minOf(1, sizes.size - 1)) ?: return null
    val can = sizes.filter { it.available != 0 }
    return if (middle in can || can.isEmpty()) middle else can.first()
}

private const val MOST = 20
private const val LINES = 30

fun List<CartLine>.with(sizeId: Int, qty: Int): List<CartLine> {
    val n = qty.coerceAtMost(MOST)
    return when {
        n <= 0 -> filter { it.size_id != sizeId }
        any { it.size_id == sizeId } -> map { if (it.size_id == sizeId) it.copy(qty = n) else it }
        else -> (this + CartLine(sizeId, n)).takeLast(LINES)
    }
}

fun List<CartLine>.qty(sizeId: Int) = find { it.size_id == sizeId }?.qty ?: 0
