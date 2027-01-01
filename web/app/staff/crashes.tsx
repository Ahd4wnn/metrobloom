import { useRevalidator } from "react-router";
import { load } from "../lib/load.server";
import { send, useAction } from "../lib/send";
import { count, date, time } from "../lib/words";
import { Button, Head, Tabs, Trouble } from "../ui";
import type { Route } from "./+types/crashes";

type Crash = { id: number; source: string; title: string; place: string; detail: string; device: string; count: number; first_at: string; last_at: string; fixed_at: string | null };
const FROM: Record<string, string> = { server: "Server", job: "Background job", website: "Website server", browser: "Browser", android: "Android app", ios: "iPhone app" };
const at = (iso: string) => `${date(iso)}, ${time(iso)}`;
export const meta = ({ loaderData: d }: Route.MetaArgs) => [{ title: `${d && !d.fixed && d.rows.length ? `(${d.rows.length}) ` : ""}Crashes | MetroBloom` }, { name: "robots", content: "noindex" }];
export async function loader({ request }: Route.LoaderArgs) {
  const fixed = new URL(request.url).searchParams.has("fixed");
  return { fixed, rows: await load<Crash[]>(request, `/admin/crashes?fixed=${fixed}`) };
}

export default function Crashes({ loaderData: { fixed, rows } }: Route.ComponentProps) {
  const { run, busy, problem } = useAction(), fresh = useRevalidator();
  return (
    <>
      <Head title="Crashes" note={fixed ? "If one of these happens again, it moves back to Open." : "Every crash is listed once, the latest first. Fix it, then mark it as fixed."} />
      <Tabs label="Crashes" at={fixed ? "Fixed" : "Open"} items={[["Open", "/staff/crashes"], ["Fixed", "/staff/crashes?fixed"]]} />
      <Trouble of={problem} />
      {rows.length === 0 ? <p className="empty">{fixed ? "Nothing has been marked as fixed yet." : "Nothing has crashed."}</p> : rows.map((c) => (
        <section className="panel crash" aria-labelledby={`c${c.id}`} key={c.id}>
          <p className="muted">{FROM[c.source]}, {count(c.count, "time")}, last on {at(c.last_at)}</p>
          <h2 id={`c${c.id}`} className="t20">{c.title}</h2>
          {c.place && <p>{c.place}</p>}
          <details><summary>Details for the developer</summary>
            <p className="muted">First on {at(c.first_at)}{c.device && `. ${c.device}`}</p>
            {c.detail && <pre tabIndex={0} aria-label="Where in the code">{c.detail}</pre>}
          </details>
          {!fixed && <Button busy={busy} aria-label={`Mark as fixed: ${c.title}`} onClick={() => run(async () => { await send("POST", `/admin/crashes/${c.id}/fixed`); await fresh.revalidate(); })}>Mark as fixed</Button>}
        </section>
      ))}
    </>
  );
}
