// Shows a notification for orders that wait to be confirmed, also while MetroBloom is closed. The push itself carries no words.
addEventListener("push", (e) => e.waitUntil((async () => {
  let title = "An order is waiting to be confirmed", body = "Open MetroBloom to see it.", url = "/staff/orders";
  try {
    const r = await fetch("/api/v1/alerts"), { orders } = r.ok ? await r.json() : {};
    if (orders?.length === 0) { title = "Every order is confirmed"; body = "Nothing is waiting now."; }
    if (orders?.length) { const [o] = orders; title = orders.length === 1 ? title : `${orders.length} orders are waiting to be confirmed`; body = `${o.number}, ${o.plants}, ${o.shop}`; if (orders.length === 1) url += `/${o.number}`; }
  } catch {}
  await registration.showNotification(title, { body, tag: "orders", renotify: true, requireInteraction: true, icon: "/icon-192.png", data: url });
})()));
addEventListener("notificationclick", (e) => {
  e.notification.close();
  e.waitUntil((async () => {
    const url = e.notification.data ?? "/staff/orders", open = (await clients.matchAll({ type: "window", includeUncontrolled: true })).find((c) => new URL(c.url).pathname.startsWith("/staff"));
    if (!open) return clients.openWindow(url);
    await open.focus(); return open.navigate(url).catch(() => {}); // a page this worker does not control stays where it is, and rings
  })());
});
