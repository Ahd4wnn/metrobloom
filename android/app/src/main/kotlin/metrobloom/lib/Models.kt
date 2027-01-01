package metrobloom.lib

import kotlinx.serialization.Serializable

@Serializable data class Size(val id: Int, val label: String, val height_cm: Int, val price_paise: Long, val available: Int? = null)
@Serializable data class InCategory(val id: Int, val slug: String, val name: String)
@Serializable data class Plant(
    val id: Int, val slug: String, val name: String, val fact: String, val arrives: String, val description: String,
    val light: String, val water: String, val difficulty: String, val pet_safe: Boolean,
    val places: List<String>, val photos: List<String>, val categories: List<InCategory>, val sizes: List<Size>,
)
@Serializable data class Plants(val plants: List<Plant>, val total: Int, val page_size: Int)
@Serializable data class Category(val id: Int, val slug: String, val name: String, val intro: String, val photo: String? = null, val home_tile: Int? = null)
@Serializable data class Need(val id: String, val name: String, val photo: String)
@Serializable data class Info(val delivery_fee_paise: Long, val free_delivery_from_paise: Long? = null, val cod_limit_paise: Long, val online: Boolean = true)
@Serializable data class QuoteLine(
    val size_id: Int, val qty: Int, val name: String, val slug: String, val label: String, val height_cm: Int,
    val photo: String? = null, val price_paise: Long, val available: Int? = null, val ok: Boolean,
)
@Serializable data class Quote(
    val lines: List<QuoteLine>, val unavailable: List<Int>, val items_paise: Long, val delivery_paise: Long, val total_paise: Long,
)
@Serializable data class Me(val id: Int, val name: String? = null, val phone: String, val role: String, val shop_id: Int? = null)
@Serializable data class LoggedIn(val user: Me, val mfa_required: Boolean = false, val token: String? = null)
/** The top of the home page. Without a photo it is the picture that came with the app. */
@Serializable data class AppBanner(val title: String = "Big plants, brought home", val line: String = "Across Bangalore in 24 to 72 hours", val photo: String? = null, val video: String? = null, val ratio: Float = 1.5f)
@Serializable data class Ok(val ok: Boolean = true)
@Serializable data class CodeSent(val beta_code: String? = null)

/** One plant size in the cart, which lives on the phone. */
@Serializable data class CartLine(val size_id: Int, val qty: Int)
