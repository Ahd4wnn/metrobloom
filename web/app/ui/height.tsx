// Plain outlines, drawn 1 unit to 1 cm, so they are always the true size next to the plant.
const shapes: Record<string, [number, React.ReactNode]> = {
  "a dining table": [120, <path d="M0 0h120v6H0zM8 6h6v69H8zM106 6h6v69h-6z" />],
  "a person": [48, <><circle cx="24" cy="12" r="12" /><path d="M12 28h24a12 12 0 0 1 12 12v48a5 5 0 0 1-10 0V50h-1v110a5 5 0 0 1-10 0V100h-6v60a5 5 0 0 1-10 0V50h-1v38a5 5 0 0 1-10 0V40a12 12 0 0 1 12-12z" /></>],
  "a door": [92, <path fillRule="evenodd" d="M0 0h92v210H0zM6 6v204h80V6zM12 12h68v198H12zM68 106a4 4 0 1 0 8 0 4 4 0 0 0-8 0z" />],
};

// Something everybody knows the size of: [tallest plant it suits, name, cm].
const BESIDE = [[60, "a dining table", 75], [150, "a person", 165], [Infinity, "a door", 210]] as const;
const PLANT = { src: "/photos/height-plant.webp", ratio: 0.537 };

/** One common plant, drawn as tall as the manager typed, on the same floor and scale as something familiar. */
export function HeightPicture({ cm }: { cm: number }) {
  const [, name, other] = BESIDE.find(([most]) => cm <= most)!, [wide, shape] = shapes[name];
  return (
    <div className="height" role="img" aria-label={`Drawn to scale: a plant of ${cm} cm next to ${name} of ${other} cm.`}
      style={{ "--tall": Math.max(cm, other), "--wide": Math.max(cm * PLANT.ratio, wide) } as React.CSSProperties}>
      <div className="height-floor">
        <div><img src={PLANT.src} alt="" style={{ "--cm": cm, "--ratio": PLANT.ratio } as React.CSSProperties} /></div>
        <div><svg viewBox={`0 0 ${wide} ${other}`} style={{ "--cm": other, "--ratio": wide / other } as React.CSSProperties}>{shape}</svg></div>
      </div>
      <div className="height-words"><p><span className="b">Plant with pot</span><br />{cm} cm</p><p><span className="b">{name[0].toUpperCase() + name.slice(1)}</span><br />{other} cm</p></div>
      <p className="height-note muted">An example plant, to show the height</p>
    </div>
  );
}
