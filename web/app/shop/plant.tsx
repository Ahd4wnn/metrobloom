import { useState } from "react";
import { Link } from "react-router";
import { load, pincodeOf, site } from "../lib/load.server";
import { query } from "../lib/query";
import { rupees } from "../lib/money";
import type { Info, Plant, Plants } from "../lib/types";
import { CARE, day, LIGHT, photo, pick, WATER } from "../lib/words";
import { Button, Price, ShopFrame } from "../ui";
import { Card, useAdded } from "../ui/card";
import { HeightPicture } from "../ui/height";
import type { Route } from "./+types/plant";

export async function loader({ request, params }: Route.LoaderArgs) {
  const pincode = pincodeOf(request), at = query({ pincode });
  const plant = await load<Plant>(request, `/plants/${encodeURIComponent(params.slug)}?${at}`);
  const [near, info] = await Promise.all([
    load<Plants>(request, `/plants?${query({ category: plant.categories[0]?.slug, pincode })}`), load<Info>(request, "/delivery-info"),
  ]);
  const rest = near.total > 4 ? [] : (await load<Plants>(request, `/plants?${at}`)).plants;
  const more = [...new Map([...near.plants, ...rest].map((p) => [p.id, p])).values()].filter((p) => p.id !== plant.id).sort((a, b) => Number(b.light === plant.light) - Number(a.light === plant.light)).slice(0, 4);
  return { plant, more, info, site };
}
export function meta({ loaderData: d }: Route.MetaArgs) {
  if (!d) return [{ title: "MetroBloom" }];
  const { plant: p, site } = d, about = p.description || `${p.name}. ${p.fact}. Delivered in Bangalore in 24 to 72 hours.`;
  return [
    { title: `${p.name} | MetroBloom` }, { name: "description", content: about.slice(0, 160) }, { tagName: "link", rel: "canonical", href: `${site}/p/${p.slug}` },
    { property: "og:title", content: p.name }, ...(p.photos[0] ? [{ property: "og:image", content: site + photo(p.photos[0], 1600) }] : []),
    { "script:ld+json": { "@context": "https://schema.org", "@type": "Product", name: p.name, description: about, image: p.photos.map((f) => site + photo(f, 1600)),
      offers: p.sizes.map((s) => ({ "@type": "Offer", name: s.label, price: (s.price_paise / 100).toFixed(2), priceCurrency: "INR", url: `${site}/p/${p.slug}`, availability: `https://schema.org/${s.available === 0 ? "OutOfStock" : "InStock"}` })) } },
  ];
}
export default function Page({ loaderData }: Route.ComponentProps) { return <PlantPage key={loaderData.plant.id} {...loaderData} />; }

function PlantPage({ plant: p, more, info }: Route.ComponentProps["loaderData"]) {
  const [at, setAt] = useState(() => p.sizes.indexOf(pick(p.sizes))), [view, setView] = useState("0"), [added, add] = useAdded(), [once, setOnce] = useState(false);
  const size = p.sizes[at] ?? p.sizes[0], cat = p.categories[0], gone = size.available === 0;
  const views = [...p.photos.map((_, i) => [String(i), ["Whole plant", "Close up"][i] ?? `Photo ${i + 1}`]), ["height", "Height"]];
  const free = info.free_delivery_from_paise !== null && size.price_paise >= info.free_delivery_from_paise, fee = free ? 0 : info.delivery_fee_paise;
  return (
    <ShopFrame>
      <article className="wrap product">
        <section className="gallery" aria-label="Photos">
          <div className="pic frame">
            {view === "height" ? <HeightPicture cm={size.height_cm} />
              : p.photos[+view] && <img src={photo(p.photos[+view], 1600)} alt={`${p.name}, ${views[+view][1].toLowerCase()}`} fetchPriority="high" />}
          </div>
          <div className="views">
            {views.map(([id, label]) => <button key={id} type="button" aria-pressed={view === id} onClick={() => setView(id)}>{label}</button>)}
          </div>
        </section>

        <form className="offer" onSubmit={(e) => { e.preventDefault(); add(size.id); setOnce(true); }}>
          {cat && <Link className="link" to={`/c/${cat.slug}`}>{cat.name}</Link>}
          <h1 className="t56">{p.name}</h1>
          {p.fact && <p className="t20 soft">{p.fact}</p>}
          <fieldset className={`choice choice-${p.sizes.length === 1 ? 1 : p.sizes.length % 3 === 0 ? 3 : 2}`}>
            <legend className="sr">Size</legend>
            {p.sizes.map((s, i) => (
              <label key={s.id} data-ui="choice"><input type="radio" name="size" checked={at === i} onChange={() => setAt(i)} /><span className="b">{s.label}</span><span>{s.available === 0 ? "Sold out" : `${s.height_cm} cm`}</span></label>
            ))}
          </fieldset>
          <div className="buy-bar"><p className="t32 num" aria-live="polite"><Price paise={size.price_paise} /></p><Button kind="primary" type="submit" disabled={gone}>{gone ? "Sold out" : added ? "Added" : "Add to cart"}</Button></div>
          {once && <Link className="link plain-link" to="/cart">Go to your cart</Link>}
          <dl className="rows">
            <div><dt>Delivery</dt><dd>{fee ? <Price paise={fee} /> : "Free"}, in 24 to 72 hours</dd></div>
            <div><dt>Payment</dt><dd>{!info.online ? "Cash at your door" : size.price_paise + fee <= info.cod_limit_paise ? "Online or cash at your door" : `Online only above ${rupees(info.cod_limit_paise)}`}</dd></div>
            <div><dt>Arrives</dt><dd>{size.height_cm} cm tall, pot included{p.arrives && `. ${p.arrives}`}</dd></div>
            <div><dt>Damaged?</dt><dd>Refund, with a photo in 24 hours</dd></div>
          </dl>
        </form>
      </article>

      {p.description && <section className="wrap block"><p className="about">{p.description}</p></section>}

      <section className="wrap block">
        <h2 className="t56">What it needs</h2>
        <dl className="needs-of">
          <div><dt>Light</dt><dd className="t24">{LIGHT[p.light]}</dd></div>
          <div><dt>Water</dt><dd className="t24">{WATER[p.water]}</dd></div>
          <div><dt>Care</dt><dd className="t24">{CARE[p.difficulty]}</dd></div>
          <div><dt>Cats and dogs</dt><dd className="t24">{p.pet_safe ? "Safe for pets" : "Not safe to chew"}</dd></div>
        </dl>
      </section>

      <section className="wrap block">
        <h2 className="t56">Its first month with you</h2>
        <ol className="steps">
          <li><h3 className="t24">Day 1</h3><p>Water it well and put it where it will live. Avoid moving it again.</p></li>
          <li><h3 className="t24">Week 1</h3><p>A few leaves may yellow or drop. It is getting used to your home.</p></li>
          <li><h3 className="t24">Month 1</h3><p>Water only when the top of the soil feels dry. Wait before you feed it.</p></li>
        </ol>
      </section>

      {more.length > 0 && <section className="wrap block">
        <h2 className="t56">You may also like</h2>
        <ul className={`cards cards-${more.length}`}>{more.map((x) => <Card key={x.id} p={x} />)}</ul>
      </section>}
    </ShopFrame>
  );
}
