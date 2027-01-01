import { useState } from "react";
import { data, useNavigate } from "react-router";
import { load } from "../lib/load.server";
import { send, useAction } from "../lib/send";
import type { StaffCategory } from "../lib/types";
import { photo } from "../lib/words";
import { Button, Field, Head, Select, Trouble } from "../ui";
import { PLACE } from "./categories";
import type { Route } from "./+types/category";

export const meta = ({ loaderData }: Route.MetaArgs) => [{ title: `${loaderData?.first.name} | MetroBloom` }, { name: "robots", content: "noindex" }];
export async function loader({ request, params }: Route.LoaderArgs) {
  const all = await load<StaffCategory[]>(request, "/staff/categories"), first = all.find((c) => String(c.id) === params.id);
  if (!first) throw data("", { status: 404 });
  return { first, taken: Object.fromEntries(all.filter((c) => c.home_tile && c.id !== first.id).map((c) => [c.home_tile!, c.name])) };
}

export default function Page({ loaderData: { first, taken } }: Route.ComponentProps) {
  const [c, setC] = useState(first), [f, setF] = useState({ name: c.name, intro: c.intro, home_tile: c.home_tile, visible: c.visible }), { run, busy, problem } = useAction(), up = useAction(), navigate = useNavigate();
  const set = (to: Partial<typeof f>) => setF({ ...f, ...to });
  return (
    <div className="column-form">
      <Head title={`Edit ${c.name}`} back={["Categories", "/staff/categories"]} note="This changes in every shop." />
      <form className="panel ask" onSubmit={(e) => { e.preventDefault(); run(async () => { await send("PUT", `/categories/${c.id}`, { ...f, version: c.version }); navigate("/staff/categories"); }); }}>
        <Field label="Name" name="name" value={f.name} onChange={(e) => set({ name: e.target.value })} required maxLength={40} />
        <Field label="One line about it" name="intro" value={f.intro} onChange={(e) => set({ intro: e.target.value })} maxLength={160} />
        <label className="drop" data-ui="drop"><input type="file" accept="image/jpeg,image/png,image/webp" disabled={up.busy} onChange={(e) => { const file = e.target.files?.[0]; if (file) up.run(async () => { const b = new FormData(); b.set("photo", file); setC(await send("POST", `/categories/${c.id}/photo`, b)); }); }} />{c.photo && <img src={photo(c.photo)} alt="" />}<span className="b">{up.busy ? "Uploading" : c.photo ? "Change the photo" : "Add a photo"}</span><span className="muted">For the tile on the home page</span></label>
        <Trouble of={up.problem} />
        <Select label="Customers" name="visible" value={f.visible ? "yes" : "no"} disabled={!c.plants && !f.visible} hint={!c.plants ? "Add a product to this category first." : undefined} onChange={(e) => set({ visible: e.target.value === "yes" })}><option value="yes">Can see it</option><option value="no">Cannot see it</option></Select>
        <Select label="Tile on the home page" name="tile" value={f.home_tile ?? ""} disabled={!f.visible || !c.photo} hint={f.home_tile && taken[f.home_tile] ? `This swaps places with ${taken[f.home_tile]}.` : undefined} onChange={(e) => set({ home_tile: Number(e.target.value) || null })}><option value="">Not on the home page</option>{PLACE.map((p, i) => <option key={p} value={i + 1}>{p}{taken[i + 1] ? `, now ${taken[i + 1]}` : ""}</option>)}</Select>
        <Trouble of={problem} />
        <Button kind="primary" type="submit" busy={busy}>Save category</Button>
      </form>
    </div>
  );
}
