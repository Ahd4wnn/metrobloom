# MetroBloom: full plan

Date: 2026-12-31
Status: approved by the owner on 2026-12-31

Items marked **[call]** are Claude's choices, not the owner's instructions. Change any of them before approval.

## 1. What we are building and why

MetroBloom ("Planting the metro") sells plants online and delivers them in 24–72 hours. It starts in Bangalore, then expands to Kochi, Calicut and other cities. The business already has shops with shop staff, and uses its own delivery staff.

**Goals**
- Customers in served areas can find a plant, order it and receive it within 24–72 hours.
- Each shop can run its orders from one dashboard.
- The owner can see every order and all money coming through the platform.
- Developers can see how the software is performing.
- Android and iOS apps can be added later without rebuilding the backend.

**Not in the first launch**
- Android and iOS apps (phases 2 and 3)
- Live map tracking
- Outside sellers or outside couriers
- Coupons, loyalty points, subscriptions, reviews and marketing messages
- Accountant, customer support and city manager roles
- Languages other than English

**What would make this a failure even if it works**
- Taking money for plants that are not in stock
- Cash or refunds that nobody can account for
- One shop's staff confirming another shop's orders

## 2. Build order

| Option | Trade-off | Decision |
|---|---|---|
| A. Website and dashboard, then Android, then iOS | Fastest to real orders; no app on day one | **Chosen by the owner** |
| B. Website and Android together, then iOS | App on day one; later launch | Not chosen |
| C. All three together | One launch; slowest, and every change is made three times | Not chosen |

- **Phase 1:** backend, customer website, staff dashboard, delivery screens. This document covers it in full.
- **Phase 2:** one Android app in Kotlin for customers, delivery people, shop staff and the owner (owner, 2027-01-01), using the same backend. See [its design](2027-01-01-android-app-design.md).
- **Phase 3:** iOS customer app in Swift, using the same backend. Needs a Mac.

Phases 2 and 3 each get their own short plan when they start.

## 3. Fixed technical decisions

Decided by the owner:
- Website: React. Backend: FastAPI. Database: PostgreSQL.
- Android: Kotlin. iOS: Swift.
- Hosted on the owner's own VPS, without Docker.
- Payments: Razorpay and cash on delivery.
- Domain: metrobloom.in. Main colour: orange.

Claude's calls:
- **[call]** Plant pages are rendered on the server, so Google can index them properly.
- **[call]** Nginx and systemd run everything on the VPS. Background work uses PostgreSQL, so no extra queue software is needed.
- **[call]** The API is versioned (`/api/v1`), so installed apps keep working when the website changes.
- Text on orange is white (owner's choice). It is always 20px bold or larger there, because small white text on orange is hard to read.

## 4. Roles

| Action | Customer | Owner | Shop staff | Delivery person | Admin |
|---|---|---|---|---|---|
| Browse, order, track | Yes | – | – | – | – |
| See orders | Own | All | All | Assigned to them | All, customer details masked |
| See customer phone and address | Own | All | Own shop only | Assigned, until delivered | No |
| Confirm, reject, pack, assign | No | Any shop | **Own shop only** | No | No |
| Move an order to another shop | No | Yes | No | No | No |
| Add and edit plants, prices and photos | No | Yes | Yes, for every shop | No | No |
| Add, edit, order and hide categories | No | Yes | Yes, for every shop | No | No |
| Update stock | No | Any shop | Own shop only | No | No |
| Request a refund | Own order | Yes | Own shop | No | No |
| Decide a refund | No | Any shop | Own shop only | No | No |
| Pick or change the delivery day | No | Any shop | Own shop only | No | No |
| Confirm cash handed over | No | Any shop | Own shop | No | No |
| Sales and money reports | No | All shops | No | No | No |
| Add or remove staff | No | Yes | No | No | No |
| Technical performance and crash reports | No | No | No | No | Yes |

- "Shop staff" were called managers until 2027-01-01. A shop can have as many staff and delivery people as it needs, and each person belongs to one shop. The database and API still say `manager`.
- **[call]** Plants, prices and categories are shared, so a change by any shop's staff shows in every shop. Each change is logged with who, when, and the old and new value, and the owner can see the log.
- **[call]** Plants and categories are hidden, not deleted, so old orders stay correct.
- **[call]** If two people edit the same plant or category, the second is told it changed and nothing is overwritten.
- The server checks every permission. Hiding a button is not enough.
- The first owner and the admin accounts are created on the server by a setup command. The owner adds all other staff.

**Login**
- Everyone logs in with phone number and SMS OTP.
- **[call]** Owner and admin also enter a code from an authenticator app, because those accounts can see the most.
- OTPs expire after 5 minutes, allow 5 attempts, and are limited per phone number and per connection to prevent SMS abuse.
- Removing a staff member logs them out immediately.

## 5. Customer website

**Pages:** home, category, search, plant, cart, checkout, order tracking, my orders, addresses, account, and policy pages (refund, shipping, privacy, terms, contact and grievance officer).

- The customer enters a pincode and sees the stock of the shop serving it.
- An unserved pincode shows a clear "not in your area yet" message and cannot check out.
- The delivery address must be in a pincode served by the same shop. If it is not, the cart is rechecked against the right shop.
- Changing pincode rechecks the cart and shows anything that is no longer available.
- A plant can be in several categories: at the start big plants, flowering plants, fruit trees, indoor plants and outdoor plants. Five categories have a tile on the home page, and shop staff choose which and in what order. A category with no visible plants cannot be shown.
- Search finds plants by name or category.
- Every size shows its height in cm, pot included, and a picture to scale. The picture uses the same example plant for every product. Outdoor plants say where they can live: balcony, terrace or garden.
- Each plant has photos, one useful fact, a description, sizes with prices, and care details: light, water, difficulty and pet safety.
- Customers can browse without logging in. Login is needed at checkout.
- Checkout asks for address and payment method, and shows the full price before payment.
- Customers can delete their account. Order records needed for accounts are kept without their personal details where the law allows.

## 5A. Design standard

Owner's brief: symmetric, very clean, distinctive buttons, custom gradients, ready for 2027, and nothing that looks AI-made.

- **Symmetric:** every page is balanced around a centre line. Tables and long text still align for reading, inside a balanced frame.
- **Clean:** one main action per screen. No carousels, pop-ups, chat bubbles, promo tickers or competing badges.
- **Own buttons:** one signature button shape used everywhere, with centred labels.
- **Own gradient:** a custom petal-shaped colour field. No ordinary linear gradients.
- **No AI look:** no purple glows, glass cards, emoji icons, icon-in-a-circle feature rows, filler slogans, fake reviews or invented numbers.
- **Home page:** one huge headline on orange above one group of plants, then delivery check, categories, plants with prices, and help choosing. The huge headline is the only text outside the type scale.
- **One strong colour:** orange, white, black and pale grey. Every other colour comes from the plant photos.
- **Fruit and flowers:** show them in a photo only if the plant arrives that way, or say plainly that it does not.
- **True photos:** plants for sale are shown with real photos of the real product, on one consistent background. No AI-made photos of plants for sale. The home page group picture is AI-made at the owner's request, and is decoration, not a product.
- **Loading:** a white flower opens petal by petal on orange, once per visit. It leaves when the page is ready, within about 5 seconds at most, and is skipped for people who ask for less motion.
- **Checked repeatedly:** every group of screens goes through at least three review rounds and is compared with competitors.
- Beauty never costs speed, readability or accessibility.

**Layout rules, for the website and above all the dashboard**

- **8-point grid:** spacing, control heights and line heights are multiples of 8px. 4px is allowed only inside a component, such as between an icon and its label. Borders are 1px.
- **Type scale (size/line height in px):** 12/16, 14/24, 16/24, 20/24, 24/32, 32/40, 40/48, 56/64. No other sizes. The dashboard uses 12 to 32, plus one 56px headline figure per page; 40 is for the shop.
- **Visual hierarchy:** each screen has one most important thing, seen first. Then come supporting facts, then details. Size, weight and space show importance before colour does.
- **Orange has a job:** in the dashboard it marks only the main action and things that need attention.
- **Grouping:** related items sit closer together than unrelated ones. Space separates groups before lines or boxes do.
- **Numbers:** money and counts use equal-width digits and align right in tables.
- **Easy to press:** buttons and links that act as buttons are at least 48px high.
- **Status is never colour alone:** it always has a word.
- **Anyone can use the dashboard (owner, 2027-01-01):** it must make sense on the first day, without training.
  - One menu, at the side on computers and at the bottom on phones, split into "Every day" and "Set up". Orders and refunds that wait show a number.
  - Every page has a one-word title and one sentence that says what to do there, then white panels on pale grey.
  - Plain words for each step: To confirm, To pack, To send out, On the way, Not delivered, Finished. The button on an order says the next thing to do.
  - Inside a panel, what it is stands on the left and what you do stands on the right. An order page starts with "What to do now".
  - The owner starts on Home: what is waiting, today's numbers and the last 7 days. Longer figures are under Reports.
- **Recognised standards:** WCAG 2.2 AA for accessibility, Nielsen's 10 usability heuristics and the Gestalt grouping principles.

## 6. Shops, stock and delivery slots

- Each pincode belongs to exactly one shop. The owner manages the list.
- Plants, prices and categories are the same in every shop, whoever edits them. Stock is counted per shop and per size.
- **[call]** Each shop sets aside stock for online orders and enters only that number. Walk-in sales come from the rest, so they cannot make the website oversell.
- Stock and a place in the soonest free delivery slot are reserved when an order is placed, and released if the order is unpaid, rejected or cancelled before it leaves the shop.
- Two customers can never buy the same last plant.
- **[call]** Unpaid Razorpay orders are released after 15 minutes.
- Each shop has delivery slots (a date and a time window) with a maximum number of orders. A full slot takes no more orders.
- **The shop picks the delivery day, not the customer (owner, 2027-01-01).** The customer sees "in 24 to 72 hours". Shop staff pick the day when they confirm, and the customer is told by WhatsApp. They can change it until the plants leave, and the customer is told again. Times later than the promised 72 hours are marked.
- The delivery fee and free-delivery amount are owner settings.

## 7. Order flow

| Status | Meaning | Who moves it on |
|---|---|---|
| Awaiting payment | Razorpay order not yet paid; skipped for cash | Razorpay |
| Placed | Waiting for the shop | Shop staff |
| Confirmed | Shop accepted it | Shop staff |
| Packed | Ready to go | Shop staff assign a delivery person |
| Out for delivery | Collected and on the way | Delivery person |
| Delivered | Code entered, and cash recorded if due | Finished |
| Delivery failed | Reason recorded | Shop staff reschedule or cancel |
| Rejected or cancelled | Stopped before delivery | Finished |

- **[call]** "Picked up" and "out for delivery" are one step, so delivery staff tap once.
- **[call]** If an order is not confirmed within 2 shop working hours, the owner is alerted.
- When the owner moves an order, the new shop must have the stock and room in the delivery slot. The old shop's stock and slot are released.
- **[call]** Customers can cancel until the order is packed.
- Rejecting or cancelling a paid order automatically creates a refund request.

**At the door**
- The customer has a 4-digit code on the order page and in WhatsApp.
- After 5 wrong attempts, the shop's staff can complete the delivery with a written reason, which is logged.
- Failure reasons: not home, wrong address, refused, plant damaged, other.
- When a plant comes back, shop staff mark it as restocked or written off.

## 8. Payments, cash and refunds

**Razorpay**
- The server calculates the amount. The browser's amount is never trusted.
- An order is paid only after the server verifies Razorpay's signature or its server-to-server message.
- Repeated messages from Razorpay cannot pay or refund an order twice.
- If payment arrives after the 15 minutes, the order continues if stock and the slot are still available. Otherwise a refund request is created.

**Cash on delivery**
- The order total, including delivery, must be at or below the cash limit. It starts at ₹2,000 and the owner can change it.
- The delivery person records the cash collected when completing the order.
- Each day shop staff enter the cash received from each delivery person. The system compares it with the expected amount and records any difference.
- The owner sees cash still with each person, cash handed over, and differences.
- After two cash orders fail with the reason "refused", that customer can only pay online. The owner can lift this.

**Refunds**
- A customer or shop staff ask. Shop staff decide refunds for their own shop and the owner for any shop (owner, 2027-01-01). A refusal needs a reason, and every decision shows who made it. Partial refunds are allowed.
- Total refunds can never exceed the amount paid.
- Razorpay refunds go back to the original payment method.
- Cash refunds are paid by whoever decides them, through UPI or bank transfer, and the reference number is recorded.
- **Refunds and replacements for a delivered plant are settled only at the door (owner, 2027-01-01).** The delivery person settles it with a photo, and shop staff check it. Section 3 of [the Android design](2027-01-01-android-app-design.md) has the details. **Not built yet:** the website still allows a request with a photo within 24 hours of delivery.

**Tax**
- Each product stores a tax rate, and displayed prices include tax.
- No GST is charged or shown until a GST number is entered in settings. A CA must confirm the receipt format and when GST applies.

## 9. Messages

- WhatsApp: placed, confirmed, out for delivery (with the code), delivered, failed, cancelled and refunded.
- SMS: OTP only.
- **Order alerts (owner, 2027-01-01):** while an order waits to be confirmed, the open dashboard rings at once and then once a minute for that shop's staff and for the owner, on every dashboard page, until it is confirmed or rejected. "Quiet for 10 min" pauses the orders already seen; a new one rings at once.
- **Everything about orders is live (owner, 2027-01-01):** a new order or a change shows on open pages within about a second, without a reload: the staff order pages and refunds, the delivery person's list, and the customer's order page. The Android and iOS apps must do the same.
- The same people get a notification on every device where they turned alerts on, also when the site is closed: when the order arrives, then every 10 minutes, only in the shop's opening hours. The notification service (Google, Apple, Mozilla or Microsoft) never receives order details.
- The website does this on computers and on Android now. On an iPhone it needs iOS 16.4 or later and MetroBloom added to the Home Screen; without that there is only sound while the page is open.
- **Android and iOS apps must do the same:** a ringing sound and a notification for each waiting order, for staff and the owner. They need Firebase Cloud Messaging and Apple Push Notification service, a device list per person, and `GET /alerts`.
- The owner gets the unconfirmed-order alert on WhatsApp.
- A failed message is retried and never blocks an order. The order page always shows the current status.
- New WhatsApp accounts start with a 250-message limit, so business verification should start early.

## 10. Reports

**Owner:** daily, weekly, monthly and custom dates, for all shops or one shop, with spreadsheet download.
- Sales, number of orders, average order value and best-selling plants
- Razorpay and cash totals, Razorpay fees, refunds and cash still to be handed over
- Rejected, cancelled and failed orders
- Deliveries, on-time rate and failures per delivery person

**[call]** "Cash flow" covers money passing through MetroBloom. Salaries, rent and plant purchases are not tracked in phase 1.

**Admin:** live view plus daily, weekly and monthly reports.
- Incoming requests, response times, slowest pages and errors
- Server processor, memory and disk use, and database size
- **Crash reports (owner, 2027-01-01):** crashes of the server, background jobs, website and visitors' browsers, each listed once with a count, the place in the code and the device. The admin marks one as fixed, and it opens again if it comes back. Phone numbers, emails and codes are removed. Kept 90 days. The Android and iOS apps report to the same address, `POST /crashes`.
- Failed payments, failed messages and last successful backup
- An outside uptime check alerts developers if the whole server goes down, since the server cannot report that itself

## 11. Security and backups

- Refunds, price and stock changes, cancellations, order moves, staff changes and cash differences are logged with who and when. Nobody can edit this log from the dashboard.
- HTTPS everywhere. Passwords and keys stay out of the code.
- Card details are handled by Razorpay and never reach our server.
- **[call]** The database is backed up every hour and photos every night, to storage outside the VPS, and kept for 30 days.
- A full restore is tested before launch.

## 12. Phase 1 is finished when

1. A customer can order with test Razorpay and with cash, and receive the order through every step.
2. Automated tests prove that shop staff cannot confirm another shop's order.
3. Automated tests prove that two customers cannot buy the same last plant.
4. Repeated Razorpay messages do not create a second payment or refund.
5. Cash collected, handed over and missing adds up correctly in the owner's report.
6. A backup has been restored successfully on a clean database.
7. The site works on a small phone and can be used with a keyboard and screen reader.

## 13. Needed from the owner

None of this blocks starting. All of it is needed before launch.
- Each shop's name, address, working hours and served pincodes
- First plant list with sizes, prices, stock and photos
- Delivery slots, orders per slot, delivery fee and free-delivery amount
- Names and phone numbers of shop staff and delivery people
- Logo, if there is one
- Refund, shipping and privacy policy decisions, and a grievance officer's name
- Razorpay, SMS and WhatsApp accounts, and VPS access

## 14. Left to the builder

Database layout, screen layout, React framework, libraries, exact orange shade, and how performance figures are collected and stored.
