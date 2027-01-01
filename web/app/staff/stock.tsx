import { useState } from "react";
import { useNavigate } from "react-router";
import { load } from "../lib/load.server";
import { send, useAction } from "../lib/send";
import type { Me, Shop } from "../lib/types";
import { photo } from "../lib/words";
import { Button, Head, Select } from "../ui";
import { CatalogTabs, useMe } from "./frame";
import type { Route } from "./+types/stock";

type Item = { size_id: number; plant_id: number; name: string; label: string; height_cm: number; photo: string | null; available: number };
export const meta = () => [{ title: "Stock | MetroBloom" }, { name: "robots", content: "noindex" }];
export async function loader({ request }: Route.LoaderArgs) {
  const [me, shops] = await Promise.all([load<Me>(request, "/me"), load<Shop[]>(request, "/shops")]);
  const shop = shops.find((s) => s.id === (me.shop_id ?? (Number(new URL(request.url).searchParams.get("shop")) || s.id))) ?? null;
  return { shops, shop, items: shop ? await load<Item[]>(request, `/shops/${shop.id}/stock`) : [] };
}

export default function Stock({ loaderData: { shops, shop, items } }: Route.ComponentProps) {
  const [q, setQ] = useState(""), me = useMe(), navigate = useNavigate(), plants = new Map<number, Item[]>();
  for (const i of items) if (i.name.toLowerCase().includes(q.trim().toLowerCase())) plants.set(i.plant_id, [...(plants.get(i.plant_id) ?? []), i]);
  return (
    <>
      <Head title={`Stock${shop ? ` in ${shop.name}` : ""}`} note="How many of each plant can you sell now? Change a number, then press Save." />
      <CatalogTabs at="Stock" />
      <div className="tools">
        <div className="field" data-ui="field"><label htmlFor="q">Find a plant</label><input id="q" type="search" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        {me.role === "owner" && shop && <Select label="Shop" name="shop" value={shop.id} onChange={(e) => navigate(`?shop=${e.target.value}`)}>{shops.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select>}
      </div>
      {plants.size === 0 ? <p className="empty">No plant matches.</p> : <ul className="jobs">{[...plants.values()].map(([p, ...rest]) => (
        <li key={p.plant_id} className="panel task stock">
          <div className="thing">{p.photo ? <img src={photo(p.photo)} alt="" /> : <span className="no-photo" />}<h2 className="t20">{p.name}</h2></div>
          <div>{[p, ...rest].map((i) => <Row key={`${shop!.id}-${i.size_id}`} i={i} shop={shop!.id} />)}</div>
        </li>
      ))}</ul>}
      <p className="muted">Plants in open orders are already taken off these numbers.</p>
    </>
  );
}

function Row({ i, shop }: { i: Item; shop: number }) {
  const [there, setThere] = useState(i.available), [typed, setTyped] = useState(String(i.available)), [saved, setSaved] = useState(false), { run, busy, problem } = useAction(), changed = typed !== String(there), id = `stock-${i.size_id}`;
  return (
    <form className="count" aria-label={`${i.name}, ${i.label}`} onSubmit={(e) => { e.preventDefault(); run(async () => { try { const r = await send<{ available: number }>("PUT", `/shops/${shop}/stock/${i.size_id}`, { available: Number(typed), expected: there }); setThere(r.available); setTyped(String(r.available)); setSaved(true); } catch (p: any) { if (p.code === "stock_changed") setThere(p.extra.available); throw p; } }); }}>
      <label htmlFor={id}>{i.label}<span className="muted">, {i.height_cm} cm</span></label>
      <input id={id} type="number" min={0} max={100000} required aria-label={`${i.name}, ${i.label}, ready to sell`} aria-describedby={problem ? `${id}-error` : undefined} value={typed} onChange={(e) => { setTyped(e.target.value); setSaved(false); }} />
      {changed || busy ? <Button type="submit" busy={busy} disabled={!typed}>Save</Button> : <span className="muted" role="status">{saved ? "Saved" : there ? "to sell" : "Sold out"}</span>}
      {problem && <p id={`${id}-error`} role="alert" className="field-error">{problem.message}</p>}
    </form>
  );
}
