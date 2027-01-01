import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link } from "react-router";
import { useCart } from "../lib/cart";
import { rupees } from "../lib/money";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { kind?: "primary" | "quiet" | "danger"; busy?: boolean };

export function Button({ kind = "quiet", busy = false, children, type = "button", ...rest }: ButtonProps) {
  return (
    <button data-ui="button" className={`btn btn-${kind}`} type={type} aria-busy={busy || undefined} {...rest} disabled={busy || rest.disabled}>
      <span>{children}</span>
    </button>
  );
}

export function Field({ label, error, ...rest }: { label: string; error?: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  const id = rest.id ?? rest.name!;
  return (
    <div className="field" data-ui="field">
      <label htmlFor={id}>{label}</label>
      <input id={id} aria-invalid={error ? true : undefined} aria-describedby={error ? `${id}-error` : undefined} {...rest} />
      {error && <p id={`${id}-error`} className="field-error">{error}</p>}
    </div>
  );
}

export function Select({ label, hint, children, ...rest }: { label: string; hint?: string } & React.SelectHTMLAttributes<HTMLSelectElement>) {
  const id = rest.id ?? rest.name!;
  return (
    <div className="field" data-ui="field">
      <label htmlFor={id}>{label}</label>
      <select id={id} {...rest}>{children}</select>
      {hint && <p className="muted">{hint}</p>}
    </div>
  );
}

export type Stop = { label: string; note?: ReactNode; href?: string };

/** The metro line. With `current` it shows progress; without it, every stop is equal. */
export function Line({ stops, current, selected, label }: { stops: Stop[]; current?: number; selected?: number; label: string }) {
  return (
    <ol className={`line line-${stops.length}`} data-ui="line" aria-label={label} style={{ "--stops": stops.length } as React.CSSProperties}>
      {stops.map((s, i) => {
        const state = current === undefined ? "open" : i < current ? "done" : i === current ? "now" : "next";
        const body = (
          <>
            <span className="line-label">{s.label}</span>
            {s.note && <span className="line-note">{s.note}</span>}
            {state === "done" && <span className="sr">, done</span>}
          </>
        );
        return (
          <li key={s.label} className={`stop stop-${state}`} aria-current={state === "now" ? "step" : undefined}>
            {s.href ? <Link to={s.href} aria-current={i === selected ? "page" : undefined}>{body}</Link> : <div>{body}</div>}
          </li>
        );
      })}
    </ol>
  );
}

export function Price({ paise }: { paise: number }) {
  return <span className="num">{rupees(paise)}</span>;
}

/** The first-visit loading screen: a flower that opens petal by petal. */
export function Loader() {
  return (
    <div className="loader" aria-hidden="true">
      <svg viewBox="-60 -60 120 120">
        {[0, 1, 2, 3, 4, 5, 6, 7].map((i) => <g key={i} transform={`rotate(${i * 45})`}><path d="M0-12C-17-24-15-48 0-56C15-48 17-24 0-12Z" style={{ animationDelay: `${i * 70}ms` }} /></g>)}
        <circle r="7" />
      </svg>
    </div>
  );
}

export function ShopFrame({ children }: { children: ReactNode }) {
  const inside = useCart()?.reduce((n, l) => n + l.qty, 0);
  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header className="top">
        <nav aria-label="Shop"><Link to="/#plants">Plants</Link><Link to="/plants?q=" className="wide">Search</Link></nav>
        <Link to="/" className="logo">metrobloom</Link>
        <nav aria-label="You"><Link to="/orders" className="wide">Orders</Link><Link to="/cart">{inside ? `Cart (${inside})` : "Cart"}</Link></nav>
      </header>
      <main id="main">{children}</main>
      <footer className="foot">
        <nav aria-label="Policies"><Link to="/policies/refunds">Refunds</Link><Link to="/policies/delivery">Delivery</Link><Link to="/policies/privacy">Privacy</Link></nav>
        <span>metrobloom.in</span>
        <nav aria-label="Help"><Link to="/policies/terms">Terms</Link><Link to="/policies/contact">Contact</Link><Link to="/account">Account</Link></nav>
      </footer>
    </>
  );
}

/** Plain line drawings, one for each place in the dashboard. */
const ICONS = {
  home: "M4 11l8-7 8 7v9h-5v-6H9v6H4z", orders: "M4 8l8-4 8 4v8l-8 4-8-4zM4 8l8 4 8-4M12 12v8", refunds: "M9 5L4 10l5 5M4 10h11a5 5 0 010 10h-3", cash: "M3 6h18v12H3zM12 9.5a2.5 2.5 0 100 5 2.5 2.5 0 000-5M6 9v0M18 15v0",
  reports: "M4 20h16M7 16v-5M12 16V5M17 16V9", products: "M12 21v-9M12 14c-5 0-7-3-7-8 5 0 7 3 7 8M12 11c0-4 2-6 7-6 0 4-2 6-7 6", stock: "M4 7l8-4 8 4-8 4zM4 12l8 4 8-4M4 17l8 4 8-4", categories: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
  shops: "M4 10v10h16V10M3 10l2-6h14l2 6a3 3 0 01-6 0 3 3 0 01-6 0 3 3 0 01-6 0M10 20v-5h4v5", people: "M9 4a3.5 3.5 0 100 7 3.5 3.5 0 000-7M2 20c0-4 3-6 7-6s7 2 7 6M16 4.5a3.5 3.5 0 010 6M18 14.5c2.5.8 4 2.700 4 5.5", banner: "M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4", settings: "M4 7h9M17 7h3M15 5v4M4 17h3M11 17h9M9 15v4",
  live: "M2 12h5l3-8 4 16 3-8h5", crashes: "M12 4l9 16H3zM12 10v4M12 17v0", deliveries: "M2 6h12v10H2zM14 10h4l4 3v3h-8M7 16a2 2 0 100 4 2 2 0 000-4M17 16a2 2 0 100 4 2 2 0 000-4", more: "M4 7h16M4 12h16M4 17h16", back: "M14 6l-6 6 6 6", done: "M4 12l5 5L20 6",
};
export type IconName = keyof typeof ICONS;
export const Icon = ({ of }: { of: IconName }) => <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d={ICONS[of]} /></svg>;

export type Place = { name: string; to: string; icon: IconName; n?: number };
type StaffFrameProps = { person: string; job: string; groups: { title?: string; places: Place[] }[]; at: string; onLogOut: () => void; strip?: ReactNode; toggle?: ReactNode; children: ReactNode };

/** A menu at the side on a computer, and a bar at the bottom on a phone. The bar holds four places and "More". */
export function StaffFrame({ person, job, groups, at, onLogOut, strip, toggle, children }: StaffFrameProps) {
  const all = groups.flatMap((g) => g.places), bar = all.slice(0, 4), rest = all.slice(4);
  const link = (p: Place) => <Link key={p.to} to={p.to} aria-current={p.to === at ? "page" : undefined} data-ui="place"><Icon of={p.icon} /><span>{p.name}</span>{!!p.n && <span className="n num">{p.n}<span className="sr"> waiting</span></span>}</Link>;
  const you = <div className="you"><p className="b">{person}</p><p className="muted">{job}</p>{toggle}<button type="button" className="plain link" onClick={onLogOut}>Log out</button></div>;
  return (
    <div className="desk">
      <a className="skip" href="#main">Skip to content</a>
      <aside className="side">
        <Link to={all[0].to} className="logo">metrobloom</Link>
        <nav aria-label="Main">{groups.map((g, i) => <div key={i}>{g.title && <p className="muted side-title">{g.title}</p>}{g.places.map(link)}</div>)}</nav>
        {you}
      </aside>
      <div className="area">
        <header className="phone-top"><Link to={all[0].to} className="logo">metrobloom</Link></header>
        {strip}
        <main id="main" className="staff">{children}</main>
      </div>
      <nav className="dock" aria-label="Main" style={{ "--n": bar.length + 1 } as React.CSSProperties}>
        {bar.map(link)}
        <details key={at} data-ui="place"><summary aria-current={rest.some((p) => p.to === at) ? "page" : undefined}><Icon of="more" /><span>More</span></summary><div className="sheet">{rest.map(link)}{you}</div></details>
      </nav>
    </div>
  );
}

/** The top of every dashboard page: where you are, and one sentence that says what to do here. */
export function Head({ title, note, back, children }: { title: string; note?: ReactNode; back?: [string, string]; children?: ReactNode }) {
  return (
    <header className="head">
      <div>{back && <Link className="back" to={back[1]}><Icon of="back" />{back[0]}</Link>}<h1 className="t32">{title}</h1>{note && <p className="muted">{note}</p>}</div>
      {children && <div className="head-side">{children}</div>}
    </header>
  );
}

export function Stepper({ value, max = 20, name, onChange }: { value: number; max?: number; name: string; onChange: (n: number) => void }) {
  return (
    <div className="stepper" role="group" aria-label={`Quantity of ${name}`}>
      <button type="button" aria-label={value === 1 ? `Remove ${name}` : `One less ${name}`} onClick={() => onChange(value - 1)}>−</button>
      <span className="num b" aria-live="polite">{value}</span>
      <button type="button" aria-label={`One more ${name}`} disabled={value >= max} onClick={() => onChange(value + 1)}>+</button>
    </div>
  );
}

/** What went wrong, said where the person is looking. */
export function Trouble({ of }: { of: { message: string; extra?: Record<string, any> } | null }) {
  // A mistake in the form as a whole, such as two delivery times that overlap, says more than "Please check".
  const whole = Object.entries<string>(of?.extra?.fields ?? {}).find(([at]) => /^(slots\.\d+)?$/.test(at))?.[1];
  return of && <p className="field-error trouble" role="alert">{whole ?? of.message}</p>;
}

export function LinkButton({ to, kind = "quiet", children, ...rest }: { to: string; kind?: "primary" | "quiet" } & Omit<React.ComponentProps<typeof Link>, "to">) {
  return <Link to={to} className={`btn btn-${kind}`} data-ui="button" {...rest}><span>{children}</span></Link>;
}

export function Tabs({ label, at, items }: { label: string; at: string; items: [string, string][] }) {
  return <nav className="tabs" aria-label={label} style={{ "--n": items.length } as React.CSSProperties}>{items.map(([name, href]) => <Link key={name} to={href} aria-current={name === at ? "page" : undefined}>{name}</Link>)}</nav>;
}

export type Task = { icon: IconName; title: string; note: string; go: string; to: string };
/** Things that wait for this person, the most urgent first. */
export function Todo({ items }: { items: Task[] }) {
  return <ul className="jobs">{items.map((t, i) => <li key={t.title} className="job job-todo"><span className="job-icon"><Icon of={t.icon} /></span><div><p className="t20">{t.title}</p><p className="muted">{t.note}</p></div><LinkButton to={t.to} kind={i ? "quiet" : "primary"}>{t.go}</LinkButton></li>)}</ul>;
}
