export type Size = { id: number; label: string; height_cm: number; price_paise: number; available: number | null; active?: boolean };
export type Plant = {
  id: number; slug: string; name: string; fact: string; arrives: string; description: string;
  light: "full_sun" | "bright" | "low"; water: "two_days" | "twice_week" | "once_week" | "rare"; difficulty: "easy" | "medium" | "hard";
  pet_safe: boolean; places: string[]; photos: string[];
  categories: { id: number; slug: string; name: string }[]; sizes: Size[];
};
export type StaffPlant = Plant & { tax_rate_bp: number; active: boolean; version: number };
export type Need = { id: string; name: string; photo: string };
export type Plants<T = Plant> = { plants: T[]; total: number; page_size: number };
export type Category = { id: number; slug: string; name: string; intro: string; photo: string | null; home_tile: number | null };
export type StaffCategory = Category & { visible: boolean; version: number; plants: number };
/** `photo` is empty for the picture the app was made with. */
export type Banner = { title: string; line: string; photo: string | null; video: string | null; ratio: number };
export type Info = { delivery_fee_paise: number; free_delivery_from_paise: number | null; cod_limit_paise: number; online: boolean };
/** What a customer sees of an order. The day is empty until the shop confirms it. */
export type MyOrder = Omit<Order, "slot"> & { slot: Slot | null };
export type Slot = { id: number; starts_at: string; ends_at: string; full: boolean };
export type QuoteLine = { size_id: number; qty: number; name: string; slug: string; label: string; height_cm: number; photo: string | null; price_paise: number; available: number | null; ok: boolean };
export type Quote = { lines: QuoteLine[]; unavailable: number[]; items_paise: number; delivery_paise: number; total_paise: number; cod_allowed: boolean; cod_reason: "online_only" | "over_limit" | null; cod_limit_paise: number; online: boolean; full: boolean };
export type Address = { id: number; name: string; phone: string; line1: string; line2: string; landmark: string; pincode: string };
export type Me = { id: number; name: string | null; phone: string; role: "customer" | "owner" | "manager" | "rider" | "admin"; shop_id: number | null };
export type Status = "awaiting_payment" | "placed" | "confirmed" | "packed" | "out_for_delivery" | "delivered" | "delivery_failed" | "rejected" | "cancelled";
export type Refund = { id: number; amount_paise: number; reason: string; status: "requested" | "declined" | "processing" | "paid"; decision_reason: string | null; created_at: string; paid_at: string | null };
export type OrderItem = { id: number; size_id: number; name: string; label: string; price_paise: number; qty: number; slug: string; photo: string | null; tax_paise?: number; tax_rate_bp?: number };
type Times = "created_at" | "placed_at" | "confirmed_at" | "packed_at" | "out_at" | "delivered_at" | "closed_at";
export type Order = {
  number: string; status: Status; payment_method: "razorpay" | "cod"; items_paise: number; delivery_paise: number; total_paise: number; paid: boolean;
  shop: { id: number; name: string }; slot: Slot; customer_name: string; phone: string | null; address: Omit<Address, "id" | "name" | "phone"> | null;
  rider: { id: number; name: string } | null; reason: string | null; times: Record<Times, string | null>; items: OrderItem[]; gstin?: string; refunds?: Refund[]; received_paise?: number;
  /* the customer's own view */ code?: string | null; rider_phone?: string | null; shop_phone?: string; can_cancel?: boolean; refund_until?: string | null; pay?: { key: string; order_id: string; until: string } | null;
  /* the shop's and delivery person's view */ code_locked?: boolean; to_collect_paise?: number;
};
export type Shop = { id: number; name: string; address: string; phone: string; city: string; hours: Record<string, [string, string]>; active: boolean; pincodes: string[] };
