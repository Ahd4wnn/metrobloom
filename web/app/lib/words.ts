import type { Order, Plant, Size, Slot, Status } from "./types";

const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
// Worked out by hand so the server and every browser write exactly the same words.
const india = (iso: string | number) => new Date(new Date(iso).getTime() + 5.5 * 3600_000);
export const time = (iso: string) => { const d = india(iso), h = d.getUTCHours(), m = d.getUTCMinutes(); return `${h % 12 || 12}${m ? `:${String(m).padStart(2, "0")}` : ""} ${h < 12 ? "am" : "pm"}`; };
export const date = (iso: string | number) => { const d = india(iso); return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`; };
export const weekday = (iso: string) => DAYS[india(iso).getUTCDay()];
export const day = (iso: string) => `${weekday(iso)} ${date(iso)}`;
export const isoDay = (at: string | number) => india(at).toISOString().slice(0, 10);
export const hours = (s: Slot) => `${time(s.starts_at)} to ${time(s.ends_at)}`;
export const slotShort = (s: Slot) => `${weekday(s.starts_at).slice(0, 3)}, ${hours(s)}`;
/** Where an order is, in the same words on every dashboard page. */
export const STATE: Record<Status, string> = { awaiting_payment: "Not paid yet", placed: "To confirm", confirmed: "To pack", packed: "To send out", out_for_delivery: "On the way", delivery_failed: "Not delivered", delivered: "Delivered", cancelled: "Cancelled", rejected: "Rejected" };
/** Staff see a day only once someone has picked it. */
export const dayOf = (o: Order) => (o.times.confirmed_at ? slotShort(o.slot) : "No day yet");
export const stamp = (iso: string) => `${weekday(iso).slice(0, 3)}, ${time(iso)}`;
export const phone = (p: string) => p.replace(/^\+91(\d{5})(\d{5})$/, "$1 $2");
export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const list = (o: Pick<Order, "items">) => (o.items.length > 2 ? `${o.items[0].name} and ${o.items.length - 1} more` : o.items.map((i) => i.name).join(" and "));

export const LIGHT: Record<Plant["light"], string> = { full_sun: "Full sun, 4 hours or more", bright: "Bright, not direct sun", low: "Low to bright" };
export const WATER: Record<Plant["water"], string> = { two_days: "Every two days", twice_week: "Twice a week", once_week: "Once a week", rare: "Every 2 to 3 weeks" };
export const CARE: Record<Plant["difficulty"], string> = { easy: "Easy for beginners", medium: "Needs some care", hard: "For experienced growers" };
export const needs = [
  { id: "shade", name: "Little sunlight", note: "Plants that do not need direct sun" },
  { id: "dry", name: "I forget to water", note: "Happy with water every 2 to 3 weeks" },
  { id: "pets", name: "Cats or dogs at home", note: "Plants that are safe if chewed" },
  { id: "first", name: "I've never kept a plant", note: "Hard to get wrong" },
  { id: "budget", name: "Something under ₹500", note: "Good plants, small price" },
  { id: "tall", name: "A view to hide", note: "Plants 90 cm or taller" },
];
/** The size a card shows: the middle one if it can be bought, otherwise the first that can. */
export function pick(sizes: Size[]) {
  const can = sizes.filter((s) => s.available !== 0), middle = sizes[Math.min(1, sizes.length - 1)];
  return can.includes(middle) || !can.length ? middle : can[0];
}
export const photo = (name: string, width: 480 | 1600 = 480) => `/media/${name}-${width}.webp`;
