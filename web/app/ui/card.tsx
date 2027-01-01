import { useEffect, useState } from "react";
import { Link } from "react-router";
import { addToCart } from "../lib/cart";
import type { Plant } from "../lib/types";
import { photo, pick } from "../lib/words";
import { Button, Price } from ".";

/** "Added" for a moment after each press, so nobody wonders whether it worked. */
export function useAdded() {
  const [at, setAt] = useState(0);
  useEffect(() => { if (!at) return; const t = setTimeout(() => setAt(0), 1600); return () => clearTimeout(t); }, [at]);
  return [at > 0, (size_id: number) => { addToCart(size_id); setAt(Date.now()); }] as const;
}

/** One plant for sale: what it is, one useful fact, its height, its price. */
export function Card({ p }: { p: Plant }) {
  const size = pick(p.sizes), [added, add] = useAdded();
  if (!size) return null;
  return (
    <li className="card">
      <Link to={`/p/${p.slug}`}>
        <span className="pic">{p.photos[0] && <img src={photo(p.photos[0])} alt="" loading="lazy" />}</span>
        <span className="t20">{p.name}</span>
        <span className="muted">{p.fact}</span>
        <span>{size.height_cm} cm tall</span>
        <span className="b"><Price paise={size.price_paise} /></span>
      </Link>
      {size.available === 0 ? <Button disabled>Sold out</Button> : <Button aria-label={`Add ${p.name}, ${size.height_cm} cm, to cart`} onClick={() => add(size.id)}>{added ? "Added" : "Add to cart"}</Button>}
    </li>
  );
}
