import { data, Form, Link, useSearchParams } from "react-router";
import { load, pincodeOf } from "../lib/load.server";
import { query } from "../lib/query";
import type { Category, Plants } from "../lib/types";
import { count, needs } from "../lib/words";
import { Button, LinkButton, ShopFrame } from "../ui";
import { Card } from "../ui/card";
import type { Route } from "./+types/list";

const PLACES = [["", "Anywhere"], ["balcony", "Balcony"], ["terrace", "Terrace"], ["garden", "Garden"]];

/** One category, one shortcut such as "Little sunlight", or a search. */
export async function loader({ request, params }: { request: Request; params: { slug?: string } }) {
  const url = new URL(request.url), get = (k: string) => url.searchParams.get(k);
  const categories = await load<Category[]>(request, "/categories");
  const category = params.slug ? categories.find((c) => c.slug === params.slug) : null;
  const need = params.slug ? null : needs.find((n) => n.id === get("need"));
  if (params.slug && !category) throw data("", { status: 404 });
  const page = Math.max(1, Number(get("page")) || 1), place = PLACES.some(([id]) => id && id === get("place")) ? get("place") : null, q = category || need ? null : (get("q") ?? "").slice(0, 60);
  const found = await load<Plants>(request, `/plants?${query({ category: category?.slug, need: need?.id, place, q, page, pincode: pincodeOf(request) })}`);
  return { ...found, page, place, q, title: category?.name ?? need?.name ?? "Search", intro: category?.intro ?? (need ? `${need.note}.` : null), others: categories.filter((c) => c.id !== category?.id), byPlace: !!category && (!!place || found.plants.some((p) => p.places.length > 0)) };
}
export const meta = ({ loaderData: d }: Route.MetaArgs) => [{ title: `${d?.title ?? "Plants"} | MetroBloom` }, ...(d?.intro ? [{ name: "description", content: d.intro }] : [])];

export default function List({ loaderData: d }: Route.ComponentProps) {
  const [params, setParams] = useSearchParams();
  const turn = (page: number) => { const p = new URLSearchParams(params); p.set("page", String(page)); return `?${p}`; };
  const last = Math.max(1, Math.ceil(d.total / d.page_size));
  return (
    <ShopFrame>
      <header className="shelf-top">
        <h1 className="t56">{d.title}</h1>
        {d.q !== null
          ? <Form action="/plants" className="search" role="search"><input key={d.q} type="search" name="q" defaultValue={d.q} maxLength={60} aria-label="Search for a plant" placeholder="Lemon, palm, flowering" /><Button type="submit">Search</Button></Form>
          : d.intro && <p className="shelf-intro">{d.intro}</p>}
      </header>
      <div className="wrap shelf">
        {d.byPlace && (
          <fieldset className="filter">
            <legend>Where will it live?</legend>
            {PLACES.map(([id, name]) => <label key={id}><input type="radio" name="place" checked={(d.place ?? "") === id} onChange={() => setParams(id ? { place: id } : {}, { preventScrollReset: true })} />{name}</label>)}
          </fieldset>
        )}
        <p className="muted" aria-live="polite">{d.total ? count(d.total, "plant") : d.q ? `No plant matches "${d.q}". Try another name, or choose a type below.` : "Nothing here yet. Try another type below."}</p>
        <ul className={`cards cards-${Math.min(d.plants.length, 4)}`}>{d.plants.map((p) => <Card key={p.id} p={p} />)}</ul>
        {last > 1 && <nav className="act-pair act pages" aria-label="Pages">{d.page > 1 && <LinkButton to={turn(d.page - 1)}>Back</LinkButton>}{d.page < last && <LinkButton to={turn(d.page + 1)}>More plants</LinkButton>}</nav>}
        <nav className="more" aria-label="Other categories">
          <h2 className="t24">Other plants</h2>
          <ul>{d.others.map((c) => <li key={c.id}><Link to={`/c/${c.slug}`}>{c.name}</Link></li>)}</ul>
        </nav>
      </div>
    </ShopFrame>
  );
}
