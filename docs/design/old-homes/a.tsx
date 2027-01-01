import { useState } from "react";
import "@fontsource/alegreya-sans/400.css";
import "@fontsource/alegreya-sans/500.css";
import "@fontsource/alegreya-sans/700.css";
import { rupees } from "../lib/money";
import { plant } from "./care";
import "./a.css";

export const meta = () => [{ title: "MetroBloom: home page A, Window light" }];

const times = [
  { id: "morning", name: "Morning", say: "Early sun is gentle. Most plants can sit right in it." },
  { id: "midday", name: "Midday", say: "If you can read here without a lamp, a rubber plant will be happy." },
  { id: "afternoon", name: "Afternoon", say: "This sun is hot. Keep leaves a step back from the glass." },
  { id: "night", name: "Night", say: "Nothing to do now. Check the soil in the morning." },
];
const spots = [
  { title: "Beside the window", note: "Sun lands here for a few hours", ids: ["areca", "monstera"] },
  { title: "Across the room", note: "Bright all day, no direct sun", ids: ["rubber", "lily"] },
  { title: "The dim corner", note: "Hallways, bathrooms, office desks", ids: ["snake", "zz"] },
];
const weeks = [
  { img: "door", when: "The first day", what: "Unwrap it, water it if the soil is dry, and leave it in soft light. It has had a long ride." },
  { img: "water", when: "The first week", what: "A yellow leaf or a little droop is normal. Water it only when the top inch of soil is dry." },
  { img: "hands", when: "After a month", what: "New leaves mean it has settled. Now you can move it to a bigger pot if you want to." },
];

export default function WindowLight() {
  const [now, setNow] = useState("afternoon");
  return (
    <div className="da" data-time={now}>
      <header>
          <nav aria-label="Main"><a href="#spots">Plants</a><a href="#care">Plant care</a></nav>
          <a className="mark" href="/design/a">MetroBloom</a>
          <nav aria-label="Account"><a href="/design/tracking">My order</a><a href="/design/checkout">Bag</a></nav>
      </header>
      <main>
      <section className="room">
        <h1>Where does the sun fall in your home?</h1>
        <p className="lead" aria-live="polite">{times.find((t) => t.id === now)!.say}</p>
        <fieldset className="times">
          <legend className="sr">Time of day</legend>
          {times.map((t) => (
            <label key={t.id}><input type="radio" name="time" value={t.id} checked={t.id === now} onChange={() => setNow(t.id)} />{t.name}</label>
          ))}
        </fieldset>
        <div className="view">
          {times.map((t) => (
            <img key={t.id} src={`/photos/room-${t.id}-2400.webp`} srcSet={`/photos/room-${t.id}-1400.webp 1400w, /photos/room-${t.id}-2400.webp 2400w`}
              sizes="(max-width: 767px) 225vw, 100vw" data-on={t.id === now} aria-hidden={t.id !== now}
              alt="A living room with a wooden window, a red floor, a rubber plant, a cane chair and a monstera" />
          ))}
        </div>
      </section>

      <section className="spots" id="spots">
        <h2>Find its place first, then choose the plant</h2>
        <div className="three">
          {spots.map((s) => (
            <section key={s.title}>
              <h3>{s.title}</h3>
              <p>{s.note}</p>
              <ul>
                {s.ids.map((id) => { const p = plant(id); return (
                  <li key={id}><a href="/design/plant">
                    <img src={`/photos/p-${id}-900.webp`} alt="" loading="lazy" />
                    <span>{p.name}</span><span className="price">{rupees(p.paise)}</span>
                  </a></li>
                ); })}
              </ul>
            </section>
          ))}
        </div>
      </section>

      <section className="care" id="care">
        <h2>What to expect once it's home</h2>
        <ol className="three">
          {weeks.map((w) => <li key={w.when}><img src={`/photos/${w.img}-900.webp`} alt="" loading="lazy" /><h3>{w.when}</h3><p>{w.what}</p></li>)}
        </ol>
      </section>

      <section className="end">
        <h2>Bangalore, in 24 to 72 hours</h2>
        <p>Our own people bring it to your door. Pay online, or in cash.</p>
        <a className="go" href="#spots">Choose a plant</a>
      </section>
      </main>
      <footer>Sample page. The photos are made with AI and will be replaced with our own.</footer>
    </div>
  );
}
