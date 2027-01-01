import { load } from "../lib/load.server";
import { stamp } from "../lib/words";
import { Head } from "../ui";
import { type Numbers, Routes, Speed } from "./live";
import { periodOf, PeriodPicker, periodQuery, Sum } from "./period";
import type { Route } from "./+types/health";

export const meta = () => [{ title: "Reports | MetroBloom" }, { name: "robots", content: "noindex" }];
export async function loader({ request }: Route.LoaderArgs) {
  const p = periodOf(request);
  return { p, n: await load<Numbers & { system: { cpu: number; memory: number; disk: number } }>(request, `/admin/report?${periodQuery(p)}`) };
}

export default function Health({ loaderData: { p, n } }: Route.ComponentProps) {
  const kept = (part: number) => (n.system.memory ? `${part}%` : "No data"); // a running server never uses 0% memory
  return (
    <>
      <Head title="Reports" note="How the website did in a day, week or month." />
      <section className="panel"><PeriodPicker p={p} /><div className="figure-box"><p className="muted">Requests</p><p className="t56 figure num">{n.count.toLocaleString("en-IN")}</p></div></section>
      <section className="panel"><h2 className="t24">Speed and errors</h2><Speed n={n} /></section>
      <section className="panel"><h2 className="t24">Server</h2><Sum items={[["Processor, on average", kept(n.system.cpu)], ["Memory, on average", kept(n.system.memory)], ["Disk, at most", kept(n.system.disk)], ["Last backup", n.last_backup_at ? stamp(n.last_backup_at) : "None yet"]]} /></section>
      <Routes n={n} />
    </>
  );
}
