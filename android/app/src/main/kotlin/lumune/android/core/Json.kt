package lumune.android.core

/** Lambanın mesajları için küçük ve sınırlı bir JSON okuyucu: derinliği ve boyu bellidir, bozuk mesaj yalnızca hata verir. */
class JsonError(message: String) : Exception(message)

object Json {
    private const val DEEPEST = 6

    /** Nesne -> Map, dizi -> List, yazı -> String, sayı -> Double, true/false -> Boolean, null -> null. */
    fun read(text: String): Any? = Reader(text).run {
        val value = value(0)
        blank()
        if (at != text.length) fail()
        value
    }

    fun write(value: Any?): String = when (value) {
        null -> "null"
        is String -> buildString {
            append('"')
            for (c in value) when {
                c == '"' || c == '\\' -> append('\\').append(c)
                c < ' ' -> append("\\u%04x".format(c.code))
                else -> append(c)
            }
            append('"')
        }
        is List<*> -> value.joinToString(",", "[", "]") { write(it) }
        is Map<*, *> -> value.entries.joinToString(",", "{", "}") { write(it.key.toString()) + ":" + write(it.value) }
        else -> value.toString()
    }

    private class Reader(val text: String) {
        var at = 0

        fun fail(): Nothing = throw JsonError("anlaşılmayan mesaj")
        fun blank() { while (at < text.length && text[at] in " \t\r\n") at++ }
        fun take(): Char = if (at < text.length) text[at++] else fail()
        fun taken(c: Char): Boolean { blank(); return if (at < text.length && text[at] == c) { at++; true } else false }

        fun value(depth: Int): Any? {
            if (depth > DEEPEST) fail()
            blank()
            return when (val c = take()) {
                '{' -> buildMap {
                    if (taken('}')) return@buildMap
                    do {
                        blank()
                        if (take() != '"') fail()
                        val key = string()
                        if (!taken(':')) fail()
                        put(key, value(depth + 1))
                    } while (taken(','))
                    if (!taken('}')) fail()
                }
                '[' -> buildList {
                    if (taken(']')) return@buildList
                    do add(value(depth + 1)) while (taken(','))
                    if (!taken(']')) fail()
                }
                '"' -> string()
                't' -> word("rue", true)
                'f' -> word("alse", false)
                'n' -> word("ull", null)
                else -> if (c == '-' || c in '0'..'9') number() else fail()
            }
        }

        fun word(rest: String, value: Any?): Any? = if (text.startsWith(rest, at)) { at += rest.length; value } else fail()

        fun number(): Double {
            val from = at - 1
            while (at < text.length && (text[at] in '0'..'9' || text[at] in "+-.eE")) at++
            val n = text.substring(from, at).toDoubleOrNull() ?: fail()
            return if (n.isInfinite()) fail() else n
        }

        fun string(): String = buildString {
            while (true) when (val c = take()) {
                '"' -> return@buildString
                '\\' -> when (val e = take()) {
                    'n' -> append('\n')
                    't' -> append('\t')
                    'r' -> append('\r')
                    'b' -> append('\b')
                    'f' -> append('\u000c')
                    'u' -> {
                        if (at + 4 > text.length) fail()
                        append((text.substring(at, at + 4).toIntOrNull(16) ?: fail()).toChar())
                        at += 4
                    }
                    '"', '\\', '/' -> append(e)
                    else -> fail()
                }
                else -> append(c)
            }
        }
    }
}
