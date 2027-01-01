import "@fontsource-variable/petrona/index.css";
import "@fontsource-variable/schibsted-grotesk/index.css";
import { rupees } from "../lib/money";
import { plants } from "./care";
import "./c.css";

export const meta = () => [{ title: "MetroBloom: home page C, Handed over" }];

// Nursery steps are sample copy until the shops confirm how they really work.
const steps = [
  { img: "hands", alt: "Two hands pressing soil around a young rubber plant", title: "Before it leaves us", text: "Its roots have filled the pot and it has put out new leaves. If it isn't ready to travel, it stays with us a while longer." },
  { img: "door", alt: "An areca palm wrapped in brown paper at a front door", title: "The day it arrives", text: "Our own people bring it to your door in 24 to 72 hours. Unwrap it, find it some soft light and let it rest." },
  { img: "water", alt: "A hand watering a peace lily", title: "The weeks after", text: "Push a finger into the soil. If the top inch is dry, water it. If it isn't, wait a day. That covers most of plant care." },
];

export default function HandedOver() {
  return (
    <div className="dc">
      <header>
        <nav aria-label="Main"><a href="#plants">Plants</a></nav>
        <a className="mark" href="/design/c">MetroBloom</a>
        <nav aria-label="Account"><a href="/design/checkout">Bag</a></nav>
      </header>
      <main>
      <section className="open">
        <h1>Someone looked after this plant before you</h1>
        <p>Now it's your turn. We'll show you how to keep it going.</p>
        <a className="go" href="#plants">See the plants</a>
        <img src="/photos/greenhouse-2400.webp" srcSet="/photos/greenhouse-1400.webp 1400w, /photos/greenhouse-2400.webp 2400w" sizes="(max-width: 767px) 180vw, 100vw" alt="A path between rows of young plants under green shade cloth, with the sun low at the far end" />
      </section>
      <section className="steps" aria-label="From the nursery to your home">
        {steps.map((s) => (
          <article key={s.img}>
            <img src={`/photos/${s.img}-1400.webp`} alt={s.alt} loading="lazy" />
            <div><h2>{s.title}</h2><p>{s.text}</p></div>
          </article>
        ))}
      </section>
      <section className="list" id="plants">
        <h2>Ready to go home</h2>
        <ul>
          {plants.map((p) => (
            <li key={p.id}><a href="/design/plant">
              <img src={`/photos/p-${p.id}-900.webp`} alt="" loading="lazy" />
              <h3>{p.name}</h3><p>{p.water}</p><span>{rupees(p.paise)}</span>
            </a></li>
          ))}
        </ul>
      </section>
      </main>
      <footer>Sample page. The photos are made with AI and will be replaced with our own.</footer>
    </div>
  );
}
