# Android part 1: base, shop, cart and login

**Goal:** A MetroBloom app that opens on the shop, shows every plant from our server, keeps a cart and logs a person in.

**Architecture:** One Gradle module in `android/app`, Kotlin and Jetpack Compose. `lib` talks to the server and keeps things on the phone, `look` holds the brand's parts, `shop` and `you` hold the screens. The server is not changed: customers already get a 30-day token from `POST /auth/verify` with `app: true`.

**Spec:** [2027-01-01-android-app-design.md](../specs/2027-01-01-android-app-design.md), build steps 1 and 2, and the cart from step 3.

**Not in this part:** checkout, addresses, orders, notifications, delivery, staff and owner screens. 30-day logins and the screen lock for staff come with the staff screens; until then the server's 12 hours stay.

## Rules for every task

- App ID `in.metrobloom.app`. Code package `metrobloom` (`in` is a reserved word in Kotlin). Android 8 (API 26) and newer, built for API 37.
- Colours, type and spacing as in section 5A of the full plan. White on orange only at 20 or larger. Press areas at least 48.
- No price, stock or rule is worked out in the app. Money is whole paise from the server.
- The login key is encrypted with the phone's key store and left out of backups.
- Plain English. No em dashes, no invented claims.

## What is most likely to go wrong for a person

1. No internet on opening: a clear message and "Try again", and what was loaded stays on screen.
2. The login ended on the server: the app forgets it and goes on as a visitor. It never loops.
3. A pincode or plant that is no longer sold must not hide the rest of the cart.
4. Largest text size: nothing is cut off and every button can be reached.
5. A damaged or unreadable saved login: treated as logged out, never a crash.

## Tasks

### 1. Project
`android/settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `gradle/libs.versions.toml`, `app/build.gradle.kts`, `app/src/main/AndroidManifest.xml`, `app/src/debug/` (plain http to this computer only), fonts, icon.
- [x] `gradlew assembleDebug` succeeds.

### 2. Talking to the server and remembering
`lib/Models.kt`, `lib/Api.kt` (`Api.get<T>(path, vararg query)`, `Api.post<T>(path, body)`, `class Problem(status, code, message)`), `lib/Store.kt` (`cart`, `pincode`, `me`, `token`), `lib/Words.kt` (`rupees`, `pick`, `needs`), `lib/Crash.kt`.
- [x] Tests first, in `app/src/test`: `rupees(44900) == "₹449"`, `rupees(12345650) == "₹1,23,456.50"`; `pick` takes the middle size, or the first that can be bought; the cart adds, caps at 20 and drops at 0; an error body becomes a `Problem` with the server's words; an unreadable answer becomes the general message; 401 forgets the login.

### 3. The look
`look/Theme.kt`, `look/Parts.kt`, `look/HeightPicture.kt`, `look/Bloom.kt`, `look/Load.kt` (one way to load, fail and try again).

### 4. Shop
`shop/Home.kt`, `shop/Shelf.kt` (category, shortcut and search), `shop/PlantPage.kt`, `shop/CartPage.kt`.

### 5. Login and account
`you/Login.kt` (phone, SMS code, authenticator code), `you/Account.kt`, `App.kt` (menu and pages).

### 6. Proof
`app/src/androidTest/ShopTest.kt`, run on the virtual phone against the test server on port 8001.
- [x] Open the shop, a category, a plant, choose a size, add it, see it in the cart with the server's total.
- [x] Search with no result, and with one.
- [x] Log in with a code, see the account, log out.
- [x] Android's accessibility checks pass on every screen.
- [x] Screens looked at beside the website: small phone, large phone, largest text, tablet.

## Added while building

The owner asked for these after the plan. They replace anything above that says otherwise.

- **Sign-ups first.** The first opening is one screen: sign up with a phone number, then the code, then the name. "Look around first" and "Not now" are always there. The app never asks for a pincode up front.
- **The name is asked after the code.** By then the account exists, so the question cannot cost a sign-up. Someone who already has a name is not asked.
- **It feels like an app:** four tabs that remember where you were, a sheet for sizes, minus and plus on the card, pull to refresh, a cart bar.
- **Logo:** the leaf with the name around it (`docs/logo`).
- **App banner:** the owner and the developers change it on `/staff/banner`, to a picture or a silent video. The plants on orange are the normal banner.
- **Beta login codes:** `BETA_CODES=1` shows the code on the screen for testers. Off by default, never for staff accounts, refused in production.
- **Kept on the phone:** plants, categories, photos and the banner. They show at once and without internet. Searches and personal answers are never kept this way.
- **Order updates:** notifications through Firebase, sent by the server (`backend/app/firebase.py`) next to WhatsApp. Names, addresses and door codes do not go through Google. Pressing one opens the app; opening the order itself comes with the order screens.

**The server needs for this:** `ffmpeg` (`apt install ffmpeg`), Nginx that accepts 100 MB and waits 150 seconds for `/api/v1/app-banner`, and the Firebase key file at `FIREBASE_KEY`, readable only by the app's user.

**Building the app needs** `android/app/google-services.json` from the Firebase project. It is not in git.
