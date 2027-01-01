# MetroBloom for Android: design

Date: 2027-01-01
Status: approved by the owner on 2027-01-01, with the app built first

This adds to the [full plan](2026-12-31-metrobloom-design.md). Rules already there still hold, such as who may confirm an order. **[owner]** marks the owner's decisions. **[call]** marks Claude's choices, which the owner can change.

## 1. What we are building

One Android app, written in Kotlin, for everyone who uses MetroBloom **[owner]**. It uses the same server and the same accounts as the website. After login, each person sees only their own screens.

**It must**
- let a customer find, order, pay for and track a plant as easily as on the website
- ring on a shop phone when an order waits, even when the app is closed and the screen is off
- let a delivery person finish a delivery, and settle a damaged plant, at the door
- show order changes within about two seconds while it is open

**It will not**
- have its own prices, stock or rules. The server decides those, as it does for the website.
- track anyone's location, or contain ads or outside tracking
- have offers, reviews, chat or languages other than English in the first version
- run on iPhones. That is phase 3.

**It has failed even if it works when**
- staff miss orders because the phone stayed silent
- a customer pays and the app does not show it
- a delivery person takes the wrong amount of cash

## 2. Ways to build it

| Option | Trade-off | Decision |
|---|---|---|
| One app for everyone | One thing to publish. Customers also download the staff parts, and every staff fix goes to every customer. | **Chosen by the owner** |
| A customer app and a separate staff app | Each stays small, but there are two apps to publish and look after | Not chosen |
| Customer app only | Fastest, but staff keep the weaker website alarm | Not chosen |

| Option | Trade-off | Decision |
|---|---|---|
| Kotlin with Jetpack Compose, Google's current way to build screens | Real Android screens, fast, and works with the alarm, camera and payment tools | **[call]** Chosen |
| The website inside an app | Quick, but feels like a web page, and weaker for the alarm and the camera | Not chosen |
| One shared code for Android and iPhone | Less code in total, but the owner chose Swift for the iPhone | Not chosen |

## 3. The new door rule

**[owner]** Refunds and replacements for a delivered plant are settled only at the door, while the delivery person is there. **[owner]** The delivery person settles it, and shop staff check the photo.

This replaces "report damage within 24 hours with a photo". It is a change to the server and the website too. It is built after the customer's part of the app and before the delivery screens.

**What happens**
1. The customer looks at the plants before giving the 4-digit code. Their order page says so.
2. The delivery person chooses "All good" or "Something is wrong".
3. If something is wrong, they choose which plants and how many, say whether each is damaged or the wrong plant, and take a photo.
4. The customer chooses a replacement or a refund. A replacement is offered only if the shop has that plant and size in stock.
5. The screen shows what was agreed and the exact cash to collect. The customer sees the same on their order page, then gives the code. The code is their agreement.

**The money**

| | Refund | Replacement |
|---|---|---|
| Paid online | A refund request with the photo goes to the shop's staff. They send the money back, or refuse with a reason. | Nothing more to pay |
| Paying cash | The customer does not pay for that plant | The customer pays for that plant when the new one arrives |

- **[call]** The delivery fee is charged once, with the first plants the customer keeps. If every plant is refunded, it is not charged, and an online customer gets it back too.
- **[call]** If every plant is refunded, the order ends as "Cancelled at the door". It does not count as the customer refusing a cash order.
- **[call]** A replacement is a new order linked to the first. It has no delivery fee, except when a cash customer kept nothing the first time and so has not paid the fee yet. It arrives in "To confirm", rings like any order, and staff pick its day. Its plants are reserved at the door. The cash limit and the "must pay online" rule do not apply to it.
- **[call]** A replacement can be settled at the door again, in the same way.
- If the shop cannot send the replacement after all, or the customer cancels it before it is packed, a customer who paid online gets a refund for that plant.
- **[call]** Changing one's mind is not a damaged plant. The customer refuses the whole order, as today.
- The delivery person brings the plant back. Staff record it as back in stock or thrown away, as they do for failed deliveries.
- Every rupee is counted once. A plant that was not paid for is not a sale, and a replacement is not a second sale.
- The delivery person cannot change what was agreed after the code is entered. If the code is locked after 5 wrong tries, shop staff finish the delivery with what was agreed.
- Staff refuse an online refund only when the photo does not show the problem. The customer sees the reason, and the owner sees every refusal.
- Settling at the door needs internet. If the photo cannot be sent, it stays on the phone and "Try again" sends it.
- **[call]** Reports show the owner how many plants each delivery person settled at the door, with the photos, so misuse is easy to see.

**After the door.** The customer's "Ask for a refund" page and link are removed. The home page, plant page, refund policy and the "delivered" message change to match. Shop staff and the owner can still record a refund later themselves, as they can today.

**Legal point to check before launch.** India's Consumer Protection (E-Commerce) Rules, 2020, rule 7(4), say a shop that sells its own stock online may not refuse to take back or refund goods that are defective or not as described. The rule names no "only at the door" exception. So the policy page keeps the shop's phone number and the grievance officer for a customer who finds a hidden defect later, and staff can still refund. A lawyer should read the wording.

## 4. Who sees what

The app opens on the shop. Anyone can browse without logging in. Login is by phone number and SMS code. The owner also enters the authenticator code.

| Person | Bottom menu | Also |
|---|---|---|
| Customer | Shop, Search, Cart, Orders, Account | Categories, plant pages with the height picture, checkout, addresses, policies, delete account |
| Delivery person | Deliveries, Cash | Call, map, door check, code, "could not deliver" |
| Shop staff | Orders, Refunds, Cash, Stock, More | Order page with "What to do now", alarm settings |
| Owner | Home, Orders, Refunds, Cash, More | Reports, stock and alarm settings |

- **[call]** Setting things up stays on the website in the first version: products, categories, shops, people and settings. "More" has a button that opens it. These are long forms, used rarely, and easier on a big screen.
- **[call]** The developer pages stay on the website. An admin who logs in is told so.
- The words and the order of steps are the same as on the website, so nobody learns two systems.

## 5. Look and feel

Section 5A of the full plan applies: orange, white, black and pale grey, the Anek Latin font, the 8-point grid, 8-point corners, one main button per screen, real plant photos, and white text on orange at 20 or larger.

- It follows Android habits: the back gesture, the system photo picker and share sheet, and a menu at the bottom.
- It respects the phone's larger text setting, TalkBack and reduced motion. Press areas are at least 48 high.
- The opening flower plays while the first page loads and never holds the page back.
- **[call]** Light look only in the first version, like the website.
- Tablets and unfolded phones get the two-column layouts of the website.
- Each group of screens gets three review rounds beside the website, on a small and a large phone.

## 6. The order alarm

For shop staff and the owner, while an order waits and the shop is open:
- The phone rings and shows a notification at once, then once a minute until the order is confirmed or rejected. This works with the app closed and the screen off.
- The notification shows how many orders wait and the first one's number and plants, never a customer's name, phone or address. Pressing it opens the order.
- "Quiet for 10 min" is on the notification and in the app. A new order rings anyway.
- The alarm has its own loud sound and its own volume setting in Android. **[call]** It does not take over the whole screen: Google gives that permission by default only to calling and alarm-clock apps.
- **[call]** After login, staff see a short set-up page: allow notifications, stop battery saving for MetroBloom, and "Test the alarm". Some phone makers close apps hard, so the test matters.

**How it travels.** The server tells the phone through Firebase Cloud Messaging, Google's free delivery service. This is the one part that cannot run on our own server, because it is the most reliable way to wake a sleeping Android phone. Google learns that something waits, not what. The phone then asks our server for the details.

**What can still go wrong.** No app can ring on a phone that is off, has no internet, is on Do Not Disturb, or where someone force-stopped the app. The WhatsApp message to the owner after 2 shop hours stays as the safety net.

Customers get a normal notification, with the usual sound, when the order is confirmed, on the way, delivered or cancelled, and when a refund is sent. WhatsApp messages continue. **[call]** The app asks for permission after the first order, not at first start.

## 7. How it works inside

- **Kotlin and Jetpack Compose**, one project in `android/` beside `web/` and `backend/`. Package name `in.metrobloom.app`. It cannot change after publishing.
- **Phones:** Android 8 (2017) and newer. Built for Android 17, which is on this computer. Google Play now requires at least Android 16.
- **Libraries, kept few:** Compose, Navigation, OkHttp, Kotlin serialization, Coil for photos, Firebase Messaging and Razorpay. Exact versions are fixed when the project is created.
- **Structure:** one module. A folder each for shop, delivery and staff, over one shared folder for the look and one for talking to the server.
- **Live updates:** the same live connection as the website while the app is open, and a fresh load when it comes back to the front.
- **Payment:** Razorpay's own Android screen. An order shows as paid only when our server says so. If the app closes during payment, Razorpay tells the server directly, and the order page is right when reopened.
- **Weak internet:** the last screen stays visible with a clear message and "Try again". Pressing twice, or trying again after a lost answer, never makes a second order, delivery or refund.
- **Login on the phone:** the login key is encrypted with the phone's own key store and left out of backups. **[call]** App logins last 30 days for everyone, because an alarm that stops after the website's 12 hours is useless. The owner and shop staff must unlock the app with the phone's fingerprint, face or PIN after 5 minutes away. A phone without a screen lock keeps the 12 hours. Removing a person logs them out at once.
- **Crashes** go to the existing Crashes page, which already accepts Android reports.

**Added to the server**
- the door rule
- app notifications beside the website's, with a device list for each person, and "quiet" kept per device
- 30-day app logins, and a list of a person's own logged-in phones with "Log out"
- the oldest app version still allowed, so a broken version can ask people to update
- a file on metrobloom.in that lets order links from WhatsApp open in the app
- a review login for Google (section 8)

The website and the database rules stay shared. Nothing that already works for the website may change for the app.

## 8. Google Play

- **Account:** 25 US dollars, once. Before the business is registered it has to be a personal account in the owner's name. The app can move to a business account later.
- **Testing first:** a new personal account must run a closed test with at least 12 people for 14 days in a row before the app can be public. Your staff and delivery people can be among them. Plan at least 3 weeks between the finished app and the public one.
- **Payments:** Razorpay and cash are allowed, because plants are physical goods.
- **Deleting an account** must be possible in the app and on a web page. The server and the website can already do it.
- **Google's reviewers must be able to log in** without an SMS. **[call]** They get accounts with a fixed code. Those accounts belong to a pretend shop, can never see or touch a real order, and can be switched off.
- **Privacy form:** name, phone, address, orders, door photos and crash reports, and why each is needed.
- **Signing key:** kept outside the project. The owner keeps a copy.

## 9. How it is tested

- The server's tests grow with the door rule: every mix of cash, online, refund, replacement, part of an order and all of it, and the owner's report adding up afterwards.
- Every main task is run by a robot in the real app against the test server, for each kind of person.
- Screens are compared at small, normal and large text, on a small phone, a large phone and a tablet.
- Android 8 and Android 17 on virtual phones.
- **By hand on real phones, before the public release:** the alarm overnight on at least one Samsung and one Xiaomi, Vivo, Oppo or Realme phone, a real ₹1 payment and its refund, and one full delivery on mobile internet.

## 10. Build order

The owner chose the app first.

1. **The app's base:** project, look, menu, login, errors, and what the server needs for app logins.
2. **Shop:** home, categories, search, plant page, height picture.
3. **Buying:** cart, addresses, checkout, Razorpay, cash.
4. **After buying:** orders, live tracking, account.
5. **The door rule** on the server and the website.
6. **Delivery people:** list, door check, code, cash.
7. **Shop staff and the alarm:** orders, refunds, cash, stock, and notifications for everyone. Needs the Firebase project.
8. **Owner:** Home and Reports.
9. **Release:** links, smallest allowed version, review login, reviews, real phones, closed test, public.

Each step ends with something that can be tried on a phone. Steps 1 to 8 can be built before the real server exists. Step 9 needs it.

## 11. Needed from the owner

| What | Needed for |
|---|---|
| A free Firebase project, under a Google account the business will keep (done on 1 January 2027) | Step 7, notifications |
| Razorpay test keys | Step 3 can be built without them, but not proven |
| One or two real Android phones to test on, best a staff member's own | Step 7 |
| Google Play developer account | Step 9 |
| The website on the real server at metrobloom.in | Step 9 |
| 12 or more testers | Step 9 |
| Lawyer's check of the refund wording | Before launch |

## 12. Finished when

1. A customer can order with test Razorpay and with cash on a real phone and follow the order to the door.
2. A closed app on a locked phone rings within 10 seconds of a new order on a good connection, in 20 of 20 tries, and again each minute until someone confirms.
3. A damaged plant can be settled at the door in every way in section 3, and the owner's report adds up to the rupee.
4. Automated tests prove that each person can do in the app only what section 4 of the full plan allows.
5. Every main task works with TalkBack and with the largest text.
6. Google has accepted the closed test.

## 13. Left to the builder

Database layout, screen details, animation, exact libraries within section 7, and test tools.
