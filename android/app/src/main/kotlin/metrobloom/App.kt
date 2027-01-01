package metrobloom

import android.app.Activity
import android.app.Application
import android.content.Intent
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.EnterTransition
import androidx.compose.animation.SharedTransitionLayout
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.selection.selectable
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import androidx.core.view.WindowCompat
import androidx.navigation.NavBackStackEntry
import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavGraphBuilder
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.toRoute
import coil3.ImageLoader
import coil3.SingletonImageLoader
import coil3.network.ConnectivityChecker
import coil3.network.okhttp.OkHttpNetworkFetcherFactory
import java.io.File
import kotlinx.coroutines.delay
import kotlinx.serialization.Serializable
import metrobloom.lib.Api
import metrobloom.lib.Crash
import metrobloom.lib.Plant
import metrobloom.lib.Problem
import metrobloom.lib.Store
import metrobloom.lib.Updates
import metrobloom.lib.count
import metrobloom.lib.qty
import metrobloom.look.Icons
import metrobloom.look.Ink
import metrobloom.look.Ink2
import metrobloom.look.LocalPage
import metrobloom.look.LocalShared
import metrobloom.look.Look
import metrobloom.look.Orange
import metrobloom.look.Paper
import metrobloom.look.Rule
import metrobloom.look.Type
import metrobloom.shop.CartPage
import metrobloom.shop.CheckoutPage
import metrobloom.shop.Home
import metrobloom.shop.PlantPage
import metrobloom.shop.SavedPage
import metrobloom.shop.SearchPage
import metrobloom.shop.ShelfPage
import metrobloom.shop.front
import metrobloom.you.AccountPage
import metrobloom.you.AddressesPage
import metrobloom.you.LoginPage
import metrobloom.you.OrderPage
import metrobloom.you.OrdersPage
import metrobloom.you.Welcome
import okhttp3.OkHttpClient

class App : Application() {
    override fun onCreate() {
        super.onCreate()
        Api.device = "MetroBloom/${BuildConfig.VERSION_NAME} (Android ${Build.VERSION.RELEASE}; ${Build.MANUFACTURER} ${Build.MODEL})".filter { it in ' '..'~' }
        Crash.watch(this)
        Api.folder = File(cacheDir, "answers-${BuildConfig.VERSION_CODE}")
        Store.open(this)
        Updates.open(this)
        // Photos are always asked for. Left alone, Coil does not even try when Android reports no internet, for example on a cable to the test server.
        SingletonImageLoader.setSafe { ImageLoader.Builder(it).components { add(OkHttpNetworkFetcherFactory(callFactory = { OkHttpClient() }, connectivityChecker = { ConnectivityChecker.ONLINE })) }.build() }
    }
}

class MainActivity : ComponentActivity() {
    /** The order of the notification that was pressed. */
    private var order by mutableStateOf<String?>(null)
    private fun read(intent: Intent) { order = intent.getStringExtra("order")?.takeIf { it.matches(Regex("MB-\\d+")) } }
    override fun onNewIntent(intent: Intent) { super.onNewIntent(intent); read(intent) }

    override fun onCreate(savedInstanceState: Bundle?) {
        // The app has one light look, so the bars do not follow the phone's dark mode.
        enableEdgeToEdge(SystemBarStyle.dark(Color.TRANSPARENT), SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT))
        super.onCreate(savedInstanceState)
        if (savedInstanceState == null) read(intent)
        setContent { val known = remember { Store.welcomed }; Look { if (Store.welcomed) MetroBloom(known, order) { order = null } else {
            LaunchedEffect(Unit) { try { front() } catch (_: Problem) { } } // the phone keeps the answers, so the shop is there right after the sign-up
            Welcome { Store.welcome(true) }
        } } }
    }
}

@Serializable object ShopTab
@Serializable object SearchTab
@Serializable object CartTab
@Serializable object AccountTab
@Serializable data class CategoryRoute(val slug: String)
@Serializable data class NeedRoute(val id: String)
@Serializable data class PlantRoute(val slug: String, val from: String)
@Serializable object SavedRoute
@Serializable object LoginRoute
@Serializable object CheckoutRoute
@Serializable object OrdersRoute
@Serializable object AddressesRoute
@Serializable data class OrderRoute(val number: String)

/** Every way to move between pages. */
class Go(private val nav: NavHostController) {
    /** The tab the person is in, also when they went deeper from there. */
    var at by mutableStateOf<Any>(ShopTab)
    /** Goes up when the tab they are already on is pressed again: back to the top. */
    var top by mutableIntStateOf(0)
    var typing by mutableStateOf(false)
    val known = mutableMapOf<String, Plant>()
    private var first: () -> Unit = { }

    /** The same ways, with something to do before leaving. */
    constructor(other: Go, first: () -> Unit) : this(other.nav) { this.first = first; known.putAll(other.known); also = other }
    private var also: Go? = null

    fun back() { nav.popBackStack() }
    fun category(slug: String) = nav.navigate(CategoryRoute(slug))
    fun need(id: String) = nav.navigate(NeedRoute(id))
    fun plant(slug: String, from: String = "") { first(); nav.navigate(PlantRoute(slug, from)) }
    fun plant(p: Plant, from: String) { (also ?: this).known[p.slug] = p; plant(p.slug, from) }
    fun saved() = nav.navigate(SavedRoute)
    fun login() = nav.navigate(LoginRoute)
    fun orders() = nav.navigate(OrdersRoute)
    fun addresses() = nav.navigate(AddressesRoute)
    fun order(number: String) = nav.navigate(OrderRoute(number)) { launchSingleTop = true }
    /** The order takes the place of the checkout, so going back never leads to a finished one. */
    fun ordered(number: String) = nav.navigate(OrderRoute(number)) { popUpTo<CheckoutRoute> { inclusive = true } }
    /** Someone who still has to log in does that first, and then lands on the checkout. */
    fun checkout() { nav.navigate(CheckoutRoute); if (Store.me == null) login() }
    fun account() = tab(AccountTab)
    fun shop() = tab(ShopTab)
    fun cart() = tab(CartTab)
    fun search() { typing = true; tab(SearchTab) }
    /** Each tab keeps its pages in memory. After logging out they must not greet the next person. The shop tab never holds anything private. */
    fun forget() { tabs.forEach { if (it.route != ShopTab) nav.clearBackStack(it.route) }; nav.popBackStack(at, false) }
    fun tab(route: Any) {
        if (at == route) { if (!nav.popBackStack(route, false)) nav.navigate(route); top++; return }
        at = route
        nav.navigate(route) {
            popUpTo(nav.graph.findStartDestination().id) { saveState = true }
            launchSingleTop = true
            restoreState = true
        }
    }
}

private class Tab(val name: String, val icon: ImageVector, val route: Any)

private val tabs = listOf(Tab("Shop", Icons.shop, ShopTab), Tab("Search", Icons.search, SearchTab), Tab("Cart", Icons.cart, CartTab), Tab("Account", Icons.you, AccountTab))

private fun NavBackStackEntry.tab() = tabs.find { destination.hasRoute(it.route::class) }?.route

/** The logo covers the shop while the app opens, but not for someone who just signed up. */
@Composable
fun MetroBloom(logo: Boolean, order: String?, opened: () -> Unit) {
    val nav = rememberNavController()
    val go = remember(nav) { Go(nav) }
    val entry by nav.currentBackStackEntryAsState()
    val here = entry?.destination
    val home = here == null || here.hasRoute<ShopTab>()
    var opening by rememberSaveable { mutableStateOf(logo) }
    LaunchedEffect(entry) { Crash.place = here?.route?.substringAfterLast('.').orEmpty(); entry?.tab()?.let { go.at = it } }
    val context = LocalContext.current
    var known by remember { mutableStateOf(false) }
    LaunchedEffect(Store.me?.id) {
        if (Store.me != null) { known = true; Updates.join() } else if (known) { known = false; go.forget(); Updates.clear(context) }
    }
    LaunchedEffect(Unit) { delay(4500); opening = false } // it never holds the shop back for long

    // White clock and battery on the orange home page, black ones everywhere else.
    val view = LocalView.current
    LaunchedEffect(home, opening) { (view.context as? Activity)?.window?.let { WindowCompat.getInsetsController(it, view).isAppearanceLightStatusBars = !home && !opening } }

    Box(Modifier.fillMaxSize().background(Paper)) {
        Column(Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal))) {
            SharedTransitionLayout(Modifier.weight(1f)) {
                CompositionLocalProvider(LocalShared provides this) {
                    // Tabs change in place. Going deeper comes in from the side, and back leaves the same way.
                    NavHost(
                        nav, ShopTab, Modifier.fillMaxSize(),
                        enterTransition = { if (targetState.tab() != null) fadeIn(tween(150)) else fadeIn(tween(200)) + slideInHorizontally(tween(250)) { it / 8 } },
                        exitTransition = { fadeOut(tween(100)) },
                        popEnterTransition = { fadeIn(tween(200)) },
                        popExitTransition = { if (initialState.tab() != null) fadeOut(tween(100)) else fadeOut(tween(150)) + slideOutHorizontally(tween(200)) { it / 8 } },
                    ) {
                        page<ShopTab> { Home(go) { opening = false } }
                        page<SearchTab> { SearchPage(go) }
                        page<CartTab> { CartPage(go) }
                        page<AccountTab> { AccountPage(go) }
                        page<CategoryRoute> { ShelfPage(it.toRoute<CategoryRoute>().slug, null, go) }
                        page<NeedRoute> { ShelfPage(null, it.toRoute<NeedRoute>().id, go) }
                        page<PlantRoute> { val r = it.toRoute<PlantRoute>(); PlantPage(r.slug, r.from, go) }
                        page<SavedRoute> { SavedPage(go) }
                        page<LoginRoute> { LoginPage(go) }
                        page<CheckoutRoute> { CheckoutPage(go) }
                        page<OrdersRoute> { OrdersPage(go) }
                        page<AddressesRoute> { AddressesPage(go) }
                        page<OrderRoute> { OrderPage(it.toRoute<OrderRoute>().number, go) }
                    }
                }
            }
            // A plant and the checkout have their own bar with the price, and logging in needs the room for the keyboard.
            if (here?.hasRoute<PlantRoute>() != true && here?.hasRoute<CheckoutRoute>() != true && here?.hasRoute<LoginRoute>() != true && !WindowInsets.isImeVisible) Menu(go)
        }
        LaunchedEffect(order) { if (order != null) { opening = false; go.account(); go.order(order); opened() } }
        AnimatedVisibility(opening, enter = EnterTransition.None, exit = fadeOut(tween(300))) {
            Box(Modifier.fillMaxSize().background(Orange), Alignment.Center) { Image(painterResource(R.drawable.logo), null, Modifier.size(288.dp)) } // as in drawable/opening.xml
        }
    }
}

private inline fun <reified T : Any> NavGraphBuilder.page(crossinline show: @Composable (NavBackStackEntry) -> Unit) = composable<T> { CompositionLocalProvider(LocalPage provides this) { show(it) } }

@Composable
private fun Menu(go: Go) = Column(Modifier.background(Paper)) {
    val n = Store.cart.sumOf { it.qty }
    AnimatedVisibility(n > 0 && go.at != CartTab, enter = expandVertically(tween(200)), exit = shrinkVertically(tween(150))) {
        Row(Modifier.fillMaxWidth().background(Orange).clickable(role = Role.Button, onClick = go::cart).heightIn(min = 56.dp).padding(16.dp, 8.dp), Arrangement.SpaceBetween, Alignment.CenterVertically) {
            Text(count(n, "plant"), color = Paper, style = Type.onOrange)
            Text("View cart", color = Paper, style = Type.onOrange)
        }
    }
    HorizontalDivider(color = Rule)
    Row(Modifier.fillMaxWidth().navigationBarsPadding()) {
        tabs.forEach { t ->
            val on = go.at == t.route
            Box(Modifier.weight(1f).selectable(on, role = Role.Tab) { go.tab(t.route) }, Alignment.TopCenter) {
                if (on) HorizontalDivider(thickness = 4.dp, color = Ink)
                Column(Modifier.heightIn(min = 64.dp).padding(vertical = 8.dp), Arrangement.spacedBy(4.dp, Alignment.CenterVertically), Alignment.CenterHorizontally) {
                    Icon(t.icon, null, tint = if (on) Ink else Ink2)
                    Text(t.name, style = Type.small, color = if (on) Ink else Ink2)
                }
            }
        }
    }
}
