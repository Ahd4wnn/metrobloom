import { useState } from "react";
import "@fontsource-variable/familjen-grotesk/index.css";
import { rupees } from "../lib/money";
import { plants } from "./care";
import "./b.css";

export const meta = () => [{ title: "MetroBloom: home page B, Plants speak" }];

export default function PlantsSpeak() {
  const [id, setId] = useState("rubber");
  const p = plants.find((x) => x.id === id)!;
  return (
    <div className="db">
      <header>
        <nav aria-label="Main"><a href="#all">Plants</a></nav>
        <a className="mark" href="/design/b">MetroBloom</a>
        <nav aria-label="Account"><a href="/design/checkout">Bag</a></nav>
      </header>
      <main>

      <section className="meet">
        <fieldset className="names">
          <legend className="sr">Choose a plant to meet</legend>
          {plants.map((x) => (
            <label key={x.id}><input type="radio" name="plant" checked={x.id === id} onChange={() => setId(x.id)} />{x.name}</label>
          ))}
        </fieldset>
        <h1 aria-live="polite">{p.hello}</h1>
        <div className="sheet">
          <dl><div><dt>Water me</dt><dd>{p.water}</dd></div><div><dt>Put me</dt><dd>{p.light}</dd></div></dl>
          <figure>
            {plants.map((x) => <img key={x.id} src={`/photos/p-${x.id}-1400.webp`} alt={x.id === id ? `${x.name} in a clay pot` : ""} aria-hidden={x.id !== id} data-on={x.id === id} />)}
          </figure>
          <dl><div><dt>What upsets me</dt><dd>{p.trouble}</dd></div><div><dt>Pets and children</dt><dd>{p.pets}</dd></div></dl>
        </div>
        <a className="go" href="/design/plant">Take me home, {rupees(p.paise)}</a>
        <p className="when">Delivered in Bangalore in 24 to 72 hours</p>
      </section>

      <section className="all" id="all">
        <h2>Who would suit you?</h2>
        <ul>
          {plants.map((x) => (
            <li key={x.id}><a href="/design/plant">
              <img src={`/photos/p-${x.id}-900.webp`} alt="" loading="lazy" />
              <h3>{x.name}</h3>
              <p>{x.hello}</p>
              <span>{rupees(x.paise)}</span>
            </a></li>
          ))}
        </ul>
      </section>
      </main>
      <footer>Sample page. The photos are made with AI and will be replaced with our own.</footer>
    </div>
  );
}
