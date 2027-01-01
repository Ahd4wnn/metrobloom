import { useState } from "react";
import { Link } from "react-router";
import { load, pincodeOf } from "../lib/load.server";
import { query } from "../lib/query";
import { send, useAction } from "../lib/send";
import type { Category, Info, Need, Plants } from "../lib/types";
import { needs, photo } from "../lib/words";
import { rupees } from "../lib/money";
import { Button, ShopFrame, Trouble } from "../ui";
import { Card } from "../ui/card";
import type { Route } from "./+types/home";

export const meta = () => [{ title: "MetroBloom: big plants, fruit trees and flowers delivered in Bangalore" }, { name: "description", content: "Trees, flowers and houseplants, delivered in Bangalore by our own people in 24 to 72 hours." }];

export async function loader({ request }: Route.LoaderArgs) {
  const pincode = pincodeOf(request);
  const [categories, starters, info, fits] = await Promise.all([load<Category[]>(request, "/categories"), load<Plants>(request, `/plants?${query({ need: "first", pincode })}`), load<Info>(request, "/delivery-info"), load<Need[]>(request, "/needs")]);
  return { tiles: categories.filter((c) => c.home_tile && c.photo), starters: starters.plants.slice(0, 8), info, pincode, picks: needs.flatMap((n) => { const p = fits.find((f) => f.id === n.id); return p ? [{ ...n, photo: p.photo }] : []; }) };
}

export default function Home({ loaderData: { tiles, starters, info, pincode, picks } }: Route.ComponentProps) {
  return (
    <ShopFrame>
      <section className="hero">
        <h1><span>Big plants,</span> <span>brought home</span></h1>
        <p>Trees, flowers and houseplants, delivered in Bangalore by our own people</p>
        <a className="btn btn-primary" data-ui="button" href="#plants"><span>Shop plants</span></a>
        <img src="/photos/hero-1536.webp" srcSet="/photos/hero-900.webp 900w, /photos/hero-1536.webp 1536w" sizes="(min-width: 768px) 860px, 460px" width="1536" height="1024" fetchPriority="high"
          alt="A lemon tree, fiddle-leaf fig, areca palm, bougainvillea, hibiscus, marigold and snake plant in white pots" />
      </section>

      <section className="strip">
        <Pincode known={pincode} />
        <p className="muted">Arrives damaged? Send a photo within 24 hours and get a refund.</p>
      </section>

      <section className="wrap" id="plants" aria-label="Categories">
        <ul className="kinds">
          {tiles.map((c) => <li key={c.id}><Link to={`/c/${c.slug}`}><span className="pic"><img src={photo(c.photo!, 1600)} alt="" /></span><span className="t20">{c.name}</span></Link></li>)}
        </ul>
      </section>

      {starters.length > 0 && <section className="wrap block">
        <h2 className="t56">Good plants to start with</h2>
        <ul className={`cards cards-${Math.min(starters.length, 4)}`}>{starters.map((p) => <Card key={p.id} p={p} />)}</ul>
      </section>}

      {picks.length > 0 && <section className="wrap block">
        <h2 className="t56">Not sure what to pick?</h2>
        <ul className="picks">{picks.map((n) => (
          <li key={n.id}><Link to={`/plants?need=${n.id}`}><span className="picks-words"><span className="t20">{n.name}</span><span className="muted">{n.note}</span></span><span className="pic"><img src={photo(n.photo, 1600)} alt="" loading="lazy" /></span></Link></li>
        ))}</ul>
      </section>}

      <section className="promise" aria-label="After you order">
        <p className="t24">At your door in 24 to 72 hours</p>
        <p className="t24">Our own people bring it to you</p>
        <p className="t24">{info.online ? `Pay online, or in cash up to ${rupees(info.cod_limit_paise)}` : "Pay in cash at your door"}</p>
      </section>
    </ShopFrame>
  );
}

function Pincode({ known }: { known: string | null }) {
  const [answer, setAnswer] = useState(known ? `We deliver to ${known}.` : ""), { run, busy, problem } = useAction();
  function check(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const code = String(new FormData(e.currentTarget).get("pincode")).trim(); setAnswer("");
    run(async () => {
      if (!/^[1-9]\d{5}$/.test(code)) return setAnswer("A pincode has 6 digits.");
      const { served } = await send<{ served: boolean }>("GET", `/pincodes/${code}`);
      document.cookie = served ? `pincode=${code}; path=/; max-age=31536000; samesite=lax` : "pincode=; path=/; max-age=0";
      setAnswer(served ? `We deliver to ${code}.` : `We do not deliver to ${code} yet. We are in Bangalore first.`);
    });
  }
  return (
    <>
      <form className="search" onSubmit={check} noValidate>
        <input name="pincode" inputMode="numeric" autoComplete="postal-code" maxLength={6} defaultValue={known ?? ""} aria-label="Your pincode" placeholder="Your pincode" />
        <Button type="submit" busy={busy}>Check delivery</Button>
      </form>
      <p className="b answer" role="status">{answer}</p><Trouble of={problem} />
    </>
  );
}
