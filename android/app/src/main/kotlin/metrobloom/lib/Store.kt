package metrobloom.lib

import android.content.Context
import android.content.SharedPreferences
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.edit
import java.security.KeyStore
import java.util.UUID
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** What the phone remembers: the cart, saved plants, searches and who is logged in. */
object Store {
    private lateinit var kept: SharedPreferences
    var cart by mutableStateOf(emptyList<CartLine>()); private set
    var saved by mutableStateOf(emptyList<String>()); private set
    var searches by mutableStateOf(emptyList<String>()); private set
    var me by mutableStateOf<Me?>(null); private set
    var welcomed by mutableStateOf(false); private set

    fun open(context: Context) {
        kept = context.getSharedPreferences("metrobloom", Context.MODE_PRIVATE)
        cart = read<List<CartLine>>("cart").orEmpty()
        saved = read<List<String>>("saved").orEmpty()
        searches = read<List<String>>("searches").orEmpty()
        welcomed = kept.getBoolean("welcomed", false)
        // A login that cannot be read, for example after the phone's keys were reset, is the same as none.
        val token = kept.getString("login", null)?.let { runCatching { unlock(it) }.getOrNull() }
        me = if (token != null) read<Me>("me") else null
        if (me == null) kept.edit { remove("login"); remove("me") } else Api.token = token
        Api.onLoggedOut = ::forget
    }

    private inline fun <reified T> read(key: String): T? = kept.getString(key, null)?.let { runCatching { Api.json.decodeFromString<T>(it) }.getOrNull() }

    fun setQty(sizeId: Int, qty: Int) {
        cart = cart.with(sizeId, qty)
        kept.edit { putString("cart", Api.json.encodeToString(cart)) }
    }

    /** The same order keeps the same key for an hour, so pressing again after a lost answer never makes a second one. */
    fun orderKey(order: String): String {
        val now = System.currentTimeMillis()
        read<List<String>>("attempt")?.let { (was, key, at) -> if (was == order && now - at.toLong() < 3_600_000) return key }
        return UUID.randomUUID().toString().also { kept.edit { putString("attempt", Api.json.encodeToString(listOf(order, it, "$now"))) } }
    }

    fun ordered() { cart = emptyList(); kept.edit { remove("cart"); remove("attempt") } }

    fun add(sizeId: Int) = setQty(sizeId, cart.qty(sizeId) + 1)

    /** The heart on a plant. The newest comes first. */
    fun save(slug: String, keep: Boolean) {
        saved = (if (keep) listOf(slug) else emptyList()) + (saved - slug)
        kept.edit { putString("saved", Api.json.encodeToString(saved)) }
    }

    fun searched(text: String) {
        if (text.isBlank()) return
        searches = (listOf(text.trim()) + searches.filter { !it.equals(text.trim(), true) }).take(5)
        kept.edit { putString("searches", Api.json.encodeToString(searches)) }
    }

    fun clearSearches() { searches = emptyList(); kept.edit { remove("searches") } }

    fun welcome(seen: Boolean) { welcomed = seen; kept.edit { putBoolean("welcomed", seen) } }

    fun remember(token: String, user: Me) {
        Api.token = token
        kept.edit { putString("login", lock(token)) }
        update(user)
    }

    fun update(user: Me) { me = user; kept.edit { putString("me", Api.json.encodeToString(user)) } }

    fun forget() { Api.token = null; me = null; kept.edit { remove("login"); remove("me"); remove("attempt") } }

    // The login is encrypted with a key that never leaves the phone's own key store.
    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey("login", null) as? SecretKey)?.let { return it }
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").run {
            init(KeyGenParameterSpec.Builder("login", KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
            generateKey()
        }
    }

    private fun cipher() = Cipher.getInstance("AES/GCM/NoPadding")
    private fun lock(text: String) = cipher().run { init(Cipher.ENCRYPT_MODE, key()); Base64.encodeToString(iv + doFinal(text.toByteArray()), Base64.NO_WRAP) }
    private fun unlock(text: String): String {
        val all = Base64.decode(text, Base64.NO_WRAP)
        return cipher().run { init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, all, 0, 12)); String(doFinal(all, 12, all.size - 12)) }
    }
}
