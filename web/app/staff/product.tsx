import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { load } from "../lib/load.server";
import { send, useAction } from "../lib/send";
import type { StaffCategory, StaffPlant } from "../lib/types";
import { CARE, LIGHT, photo, WATER } from "../lib/words";
import { Button, Field, Head, Price, Select, Trouble } from "../ui";
import { HeightPicture } from "../ui/height";
import { paise } from "./act";
import { useMe } from "./frame";
import type { Route } from "./+types/product";

export const meta = ({ loaderData }: Route.MetaArgs) => [{ title: `${loaderData?.plant?.name ?? "New product"} | MetroBloom` }, { name: "robots", content: "noindex" }];
export async function loader({ request, params }: Route.LoaderArgs) {
  const [plant, categories] = await Promise.all([params.id === "new" ? null : load<StaffPlant>(request, `/staff/plants/${encodeURIComponent(params.id)}`), load<StaffCategory[]>(request, "/staff/categories")]);
  return { plant, categories };
}
type Row = { id: number | null; label: string; cm: string; price: string };
const PLACES = [["balcony", "Balcony"], ["terrace", "Terrace"], ["garden", "Garden"]] as const;
const start = (p: StaffPlant | null) => ({
  name: p?.name ?? "", fact: p?.fact ?? "", arrives: p?.arrives ?? "", description: p?.description ?? "", light: p?.light ?? "bright", water: p?.water ?? "twice_week", difficulty: p?.difficulty ?? "easy", pet_safe: p?.pet_safe ?? false,
  places: p?.places ?? [], tax: String((p?.tax_rate_bp ?? 0) / 100), photos: p?.photos ?? [], active: p?.active ?? false, cats: p?.categories.map((c) => c.id) ?? [],
  rows: p?.sizes.filter((s) => s.active).map((s): Row => ({ id: s.id, label: s.label, cm: String(s.height_cm), price: String(s.price_paise / 100) })) ?? [{ id: null, label: "Medium", cm: "", price: "" }],
});

export default function Page({ loaderData }: Route.ComponentProps) { return <Editor key={loaderData.plant?.id ?? "new"} {...loaderData} />; }

function Editor({ plant: first, categories }: { plant: StaffPlant | null; categories: StaffCategory[] }) {
  const [plant, setPlant] = useState(first), [f, setF] = useState(() => start(first)), [said, setSaid] = useState(""), { run, busy, problem } = useAction(), up = useAction(), navigate = useNavigate(), me = useMe();
  const set = (to: Partial<typeof f>) => { setSaid(""); setF((old) => ({ ...old, ...to })); };
  const row = (i: number, to: Partial<Row>) => set({ rows: f.rows.map((r, n) => (n === i ? { ...r, ...to } : r)) });
  const toggle = <T,>(all: T[], one: T) => (all.includes(one) ? all.filter((x) => x !== one) : [...all, one]);
  function save(active: boolean) {
    run(async () => {
      const { tax, cats, rows, ...rest } = f;
      const body = { ...rest, active, version: plant?.version ?? 0, tax_rate_bp: Math.round(Number(tax) * 100), category_ids: cats, sizes: rows.map((r) => ({ id: r.id, label: r.label, height_cm: Number(r.cm), price_paise: paise(r.price) })) };
      const p = await send<StaffPlant>(plant ? "PUT" : "POST", plant ? `/plants/${plant.id}` : "/plants", plant ? body : { ...body, active: false, photos: [] });
      if (!plant) return navigate(`/staff/products/${p.id}`, { replace: true });
      setPlant(p); setF(start(p)); setSaid(p.active ? "Saved. Every shop now sees this." : "Saved. Customers cannot see it.");
    });
  }
  const add = (file: File) => up.run(async () => { const body = new FormData(); body.set("photo", file); const p = await send<StaffPlant>("POST", `/plants/${plant!.id}/photos`, body); setPlant(p); set({ photos: [...f.photos, p.photos.at(-1)!] }); });
  const middle = f.rows[Math.min(1, f.rows.length - 1)], [near, setNear] = useState(1), tall = f.rows[Math.min(near, f.rows.length - 1)], cm = Math.min(1000, Number(tall.cm) || 0), fields = problem?.extra.fields ?? {};
  return (
    <>
      <Head title={plant ? `Edit ${plant.name}` : "New product"} back={["Products", "/staff/products"]} note={<>Name, photos and prices change in every shop. Stock is <Link className="link" to="/staff/stock">set for each shop</Link>.</>} />
      <form className="edit" onSubmit={(e) => { e.preventDefault(); save(f.active); }}>
        <div className="panel edit-form">
          <Field label="Name" name="name" value={f.name} onChange={(e) => set({ name: e.target.value })} required maxLength={60} error={problem?.code === "name_taken" ? problem.message : fields.name} />
          <Field label="One useful fact, shown under the name" name="fact" value={f.fact} onChange={(e) => set({ fact: e.target.value })} maxLength={32} />
          {plant && <fieldset><legend>Photos</legend>
            <ul className="shots">{f.photos.map((p, i) => <li key={p}><img src={photo(p)} alt={`Photo ${i + 1}`} /><div>{i > 0 && <button type="button" className="plain link" aria-label={`Make photo ${i + 1} the first`} onClick={() => set({ photos: [p, ...f.photos.filter((x) => x !== p)] })}>Make first</button>}<button type="button" className="plain link" aria-label={`Remove photo ${i + 1}`} onClick={() => set({ photos: f.photos.filter((x) => x !== p) })}>Remove</button></div></li>)}</ul>
            <label className="drop drop-s" data-ui="drop"><input type="file" accept="image/jpeg,image/png,image/webp" disabled={up.busy} onChange={(e) => { const file = e.target.files?.[0]; e.target.value = ""; if (file) add(file); }} /><span className="b">{up.busy ? "Uploading" : "Add a photo"}</span><span className="muted">Stand back so the whole plant and pot are in it</span></label>
            <Trouble of={up.problem} />
          </fieldset>}
          <fieldset className="ticks"><legend>Categories</legend>{categories.map((c) => <label key={c.id}><input type="checkbox" checked={f.cats.includes(c.id)} onChange={() => set({ cats: toggle(f.cats, c.id) })} />{c.name}</label>)}</fieldset>
          <fieldset className="sizes"><legend>Sizes</legend>
            {f.rows.map((r, i) => (
              <div className="size" key={i} onFocus={() => setNear(i)}>
                <Field label="Size" name={`label-${i}`} value={r.label} onChange={(e) => row(i, { label: e.target.value })} required maxLength={20} />
                <Field label="Height with pot, cm" name={`cm-${i}`} type="number" min={1} max={1000} value={r.cm} onChange={(e) => row(i, { cm: e.target.value })} required />
                <Field label="Price, ₹" name={`price-${i}`} type="number" min={1} max={100000} step="0.01" value={r.price} onChange={(e) => row(i, { price: e.target.value })} required />
                <Button aria-label={`Remove size ${r.label}`} disabled={f.rows.length === 1} onClick={() => set({ rows: f.rows.filter((_, n) => n !== i) })}>Remove</Button>
              </div>
            ))}
            <Button onClick={() => set({ rows: [...f.rows, { id: null, label: "", cm: "", price: "" }] })}>Add a size</Button>
          </fieldset>
          <div className="two">
            <Select label="Light" name="light" value={f.light} onChange={(e) => set({ light: e.target.value as typeof f.light })}>{Object.entries(LIGHT).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
            <Select label="Water" name="water" value={f.water} onChange={(e) => set({ water: e.target.value as typeof f.water })}>{Object.entries(WATER).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
            <Select label="Care" name="care" value={f.difficulty} onChange={(e) => set({ difficulty: e.target.value as typeof f.difficulty })}>{Object.entries(CARE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
            <Select label="Cats and dogs" name="pets" value={f.pet_safe ? "yes" : "no"} onChange={(e) => set({ pet_safe: e.target.value === "yes" })}><option value="no">Not safe to chew</option><option value="yes">Safe for pets</option></Select>
          </div>
          <fieldset className="ticks"><legend>Can live outdoors on a</legend>{PLACES.map(([id, name]) => <label key={id}><input type="checkbox" checked={f.places.includes(id)} onChange={() => set({ places: toggle(f.places, id) })} />{name}</label>)}</fieldset>
          <Field label="How it arrives (optional)" name="arrives" value={f.arrives} onChange={(e) => set({ arrives: e.target.value })} maxLength={40} />
          <div className="field" data-ui="field"><label htmlFor="description">Description (optional)</label><textarea id="description" rows={5} value={f.description} onChange={(e) => set({ description: e.target.value })} maxLength={2000} /></div>
          <Field label="GST inside the price, %" name="tax" type="number" min={0} max={28} step="0.01" value={f.tax} onChange={(e) => set({ tax: e.target.value })} required />
        </div>
        <aside className="panel edit-side" aria-label="What customers see">
          <h2 className="t20">What customers see</h2>
          <div className="card"><div><span className="pic">{f.photos[0] && <img src={photo(f.photos[0])} alt="" />}</span><p className="t20">{f.name || "No name yet"}</p><p className="muted">{f.fact}</p><p>{middle.cm || "0"} cm tall</p><p className="b"><Price paise={paise(middle.price) || 0} /></p></div></div>
          {cm > 0 && <div className="edit-height"><HeightPicture cm={cm} /></div>}
          <Button kind="primary" type="submit" busy={busy}>{plant ? "Save changes" : "Save and add photos"}</Button>
          <Trouble of={problem} />
          <p className="muted" role="status">{said || (plant ? "Nothing changes for customers until you save." : "It stays hidden until you add a photo and show it.")}</p>
          {plant && (plant.active ? <Button kind="danger" busy={busy} onClick={() => save(false)}>Hide from the shop</Button> : <Button busy={busy} onClick={() => save(true)}>Save and show in the shop</Button>)}
          {plant?.active && me.role === "manager" && <Link className="plain-link link" to={`/p/${plant.slug}`}>See it in the shop</Link>}
        </aside>
      </form>
          </>
  );
}
