import { useSyncExternalStore } from "react";

export type Line = { size_id: number; qty: number };
const KEY = "cart", MOST = 20, none: Line[] = [];
let text: string | null = null, lines = none;

function read(): Line[] {
  let now: string | null = null;
  try { now = localStorage.getItem(KEY); } catch { return lines; }
  if (now !== text) {
    text = now;
    try { lines = (JSON.parse(now ?? "[]") as Line[]).filter((l) => Number.isInteger(l.size_id) && l.qty > 0 && l.qty <= MOST).slice(0, 30); } catch { lines = none; }
  }
  return lines;
}
function write(next: Line[]) {
  try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { lines = next; }
  dispatchEvent(new Event("cart"));
}
export function setQty(size_id: number, qty: number) {
  const now = read(), had = now.some((l) => l.size_id === size_id), n = Math.min(qty, MOST);
  write(n <= 0 ? now.filter((l) => l.size_id !== size_id) : had ? now.map((l) => (l.size_id === size_id ? { size_id, qty: n } : l)) : [...now, { size_id, qty: n }]);
}
export const addToCart = (size_id: number, qty = 1) => setQty(size_id, qty + (read().find((l) => l.size_id === size_id)?.qty ?? 0));
export const emptyCart = () => write([]);
function listen(tell: () => void) {
  addEventListener("cart", tell); addEventListener("storage", tell);
  return () => { removeEventListener("cart", tell); removeEventListener("storage", tell); };
}
/** null until the browser has read it, because the server cannot know the cart. */
export const useCart = () => useSyncExternalStore<Line[] | null>(listen, read, () => null);
