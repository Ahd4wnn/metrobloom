import { Outlet, redirect, useLocation, useNavigate, useOutletContext } from "react-router";
import { data } from "react-router";
import { load } from "../lib/load.server";
import { send } from "../lib/send";
import type { Me } from "../lib/types";
import { type Place, StaffFrame, Tabs } from "../ui";
import { useAlarm } from "./alarm";
import type { Route } from "./+types/frame";

const P = {
  home: { name: "Home", to: "/staff", icon: "home" }, orders: { name: "Orders", to: "/staff/orders", icon: "orders" }, refunds: { name: "Refunds", to: "/staff/refunds", icon: "refunds" }, cash: { name: "Cash", to: "/staff/cash", icon: "cash" }, reports: { name: "Reports", to: "/staff/sales", icon: "reports" },
  products: { name: "Products", to: "/staff/products", icon: "products" }, stock: { name: "Stock", to: "/staff/stock", icon: "stock" }, categories: { name: "Categories", to: "/staff/categories", icon: "categories" }, shops: { name: "Shops", to: "/staff/shops", icon: "shops" }, people: { name: "People", to: "/staff/people", icon: "people" }, banner: { name: "App banner", to: "/staff/banner", icon: "banner" }, settings: { name: "Settings", to: "/staff/settings", icon: "settings" },
  live: { name: "Live", to: "/staff/live", icon: "live" }, health: { name: "Reports", to: "/staff/health", icon: "reports" }, crashes: { name: "Crashes", to: "/staff/crashes", icon: "crashes" }, deliveries: { name: "Deliveries", to: "/deliver", icon: "deliveries" },
} satisfies Record<string, Place>;
/** What each person can open, the things they need most first. */
const MENU: Record<Exclude<Me["role"], "customer">, { title?: string; places: Place[] }[]> = {
  owner: [{ title: "Every day", places: [P.home, P.orders, P.refunds, P.cash, P.reports] }, { title: "Set up", places: [P.products, P.banner, P.shops, P.people, P.settings] }],
  manager: [{ title: "Every day", places: [P.orders, P.refunds, P.cash, P.stock] }, { title: "Set up", places: [P.products, P.categories] }],
  rider: [{ places: [P.deliveries] }],
  admin: [{ places: [P.live, P.health, P.crashes, P.orders, P.banner] }],
};
const JOB = { owner: "Owner", manager: "Shop staff", rider: "Delivery", admin: "Developer", customer: "" };
export const meta = () => [{ title: "MetroBloom staff" }, { name: "robots", content: "noindex" }];
// Lets staff add the dashboard to a phone's home screen, which iPhones need for notifications.
export const links = () => [{ rel: "manifest", href: "/staff.webmanifest" }, { rel: "apple-touch-icon", href: "/icon-192.png" }];
export async function loader({ request }: Route.LoaderArgs) {
  const me = await load<Me>(request, "/me"), path = new URL(request.url).pathname.replace(/\.data$/, "");
  if (me.role === "customer") throw data("", { status: 403 });
  const first = MENU[me.role][0].places[0].to;
  if (path !== first && (path === "/staff" || (me.role === "rider") !== path.startsWith("/deliver"))) throw redirect(first);
  return me;
}

export default function Frame({ loaderData: me }: Route.ComponentProps) {
  const path = useLocation().pathname, navigate = useNavigate(), alarm = useAlarm(me.role === "owner" || me.role === "manager");
  const n: Record<string, number> = { "/staff/orders": alarm.orders, "/staff/refunds": alarm.refunds }, groups = MENU[me.role as "owner"].map((g) => ({ ...g, places: g.places.map((p) => ({ ...p, n: n[p.to] })) }));
  const at = groups.flatMap((g) => g.places).find(({ to }) => path === to || (to !== "/staff" && path.startsWith(`${to}/`)))?.to ?? "/staff/products"; // the owner's stock, categories and changes sit under Products
  return <StaffFrame strip={alarm.strip} toggle={alarm.toggle} person={me.name ?? "Staff"} job={JOB[me.role]} groups={groups} at={at} onLogOut={async () => { await alarm.forget(); await send("POST", "/auth/logout").catch(() => {}); navigate("/login"); }}><Outlet context={me} /></StaffFrame>;
}
export const useMe = () => useOutletContext<Me>();
/** The owner acts for any shop. A manager acts only for their own. */
export const mayAct = (me: Me, shop_id: number) => me.role === "owner" || (me.role === "manager" && me.shop_id === shop_id);
/** Shop staff have these in their menu. The owner's menu is longer, so they sit together here. */
export const CatalogTabs = ({ at }: { at: string }) => (useMe().role === "owner" ? <Tabs label="Products" at={at} items={[["Products", "/staff/products"], ["Categories", "/staff/categories"], ["Stock", "/staff/stock"], ["Changes", "/staff/changes"]]} /> : null);
