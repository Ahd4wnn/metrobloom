// DRAFT. The owner and a lawyer must check these before launch. Names in [brackets] are still missing.
export const policies: { id: string; title: string; parts: [string, string][] }[] = [
  { id: "refunds", title: "Refunds", parts: [
    ["If a plant arrives damaged", "Open the order and send a photo within 24 hours of delivery. We check it and tell you the result."],
    ["How the money comes back", "Online payments go back to the same card, account or UPI. If you paid cash, we send the refund by UPI or bank transfer."],
    ["Cancelling", "You can cancel free of charge until the shop packs your plants. If you paid online, we refund the full amount."],
    ["What we cannot refund", "Changes after the first 24 hours, such as leaves that drop while the plant settles in or a plant that was over or under watered."],
  ] },
  { id: "delivery", title: "Delivery", parts: [
    ["When", "Between 24 and 72 hours after you order. The shop picks the day and tells you on WhatsApp when it confirms."],
    ["If that day does not suit you", "Call the shop. Its number is on your order page."],
    ["Where", "We deliver in the Bangalore pincodes our shops cover. Enter yours on the home page to check."],
    ["Who", "Our own people bring your plants. Give them the 4-digit code from your order page."],
    ["If you are not home", "We call you. If we cannot reach you, the shop contacts you with a new time."],
  ] },
  { id: "privacy", title: "Privacy", parts: [
    ["What we keep", "Your phone number, name, delivery addresses, orders, and any damage photos you send us."],
    ["Why", "To deliver your order, answer you, refund you, and keep the accounts the law asks for."],
    ["Who sees it", "The shop and delivery person handling your order, and the services that send our messages and take payments. We do not sell your details."],
    ["Notifications in the app", "Google brings them to your phone. They hold your order number, the day or a refund amount, and never your name, address or delivery code."],
    ["Your choices", "You can delete your account from the account page. Order amounts stay for our accounts, without your name, phone or address."],
    ["Grievance officer", "[Name], [email], [phone]"],
  ] },
  { id: "terms", title: "Terms", parts: [
    ["Who we are", "MetroBloom sells plants from partner shops in Bangalore. [Registered name and address]"],
    ["Plants are living things", "Photos show the kind and size of plant. Yours will differ a little in shape and number of leaves."],
    ["Prices", "The price you see at checkout, with delivery, is the price you pay."],
    ["Cash on delivery", "Available up to the limit shown at checkout. After two refused cash orders, we ask for online payment."],
  ] },
  { id: "contact", title: "Contact", parts: [["Phone and WhatsApp", "[Number], [hours]"], ["Email", "[Address]"], ["Post", "[Registered address]"]] },
];
