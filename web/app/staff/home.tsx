import { useLive } from "../lib/live";
import { load } from "../lib/load.server";
import { query } from "../lib/query";
import { rupees } from "../lib/money";
import type { Order, Status } from "../lib/types";
import { count, day, isoDay, stamp } from "../lib/words";
import { Head, Icon, LinkButton, type Task, Todo } from "../ui";
import { Bars, Sum } from "./period";
import type { OwnerRefund } from "./refunds";
import type { Report } from "./sales";
import type { Route } from "./+types/home";

export const meta = () => [{ title: "Home | MetroBloom" }, { name: "robots", content: "noindex" }];
/** The owner's first page. Everyone else is sent to their own by the frame. */
export async function loader({ request }: Route.LoaderArgs) {
  const [r, refunds, found] = await Promise.all([load<Report>(request, "/reports/sales"), load<OwnerRefund[]>(request, "/refunds"), load<{ orders: Order[]; counts: Partial<Record<Status, number>> }>(request, `/staff/orders?${query({ status: "placed" })}`)]);
  const asked = refunds.filter((x) => x.status === "requested");
  return { r, asked: { n: asked.length, paise: asked.reduce((n, x) => n + x.amount_paise, 0) }, counts: found.counts, oldest: found.orders.map((o) => o.times.placed_at!).sort()[0], today: isoDay(Date.now()) };
}

export default function Home({ loaderData: { r, asked, counts, oldest, today } }: Route.ComponentProps) {
  useLive();
  const noon = (d: string) => `${d}T12:00:00+05:30`, week = r.days.slice(-7);
  const tasks = [
    counts.placed && { icon: "orders", title: `${count(counts.placed, "order")} to confirm`, note: `The first one is waiting since ${stamp(oldest)}`, go: "Confirm", to: "/staff/orders" },
    counts.delivery_failed && { icon: "deliveries", title: `${count(counts.delivery_failed, "order")} not delivered`, note: "Deliver again, or cancel", go: "Decide", to: "/staff/orders?status=delivery_failed" },
    asked.n && { icon: "refunds", title: `${count(asked.n, "refund")} to decide`, note: `${rupees(asked.paise)} in total`, go: "Decide", to: "/staff/refunds" },
    r.cash_waiting_paise && { icon: "cash", title: `${rupees(r.cash_waiting_paise)} to collect`, note: "Your delivery people are carrying this cash", go: "Collect", to: "/staff/cash" },
  ].filter((t) => !!t) as Task[];
  return (
    <>
      <Head title="Home" note={day(noon(today))} />
      <section className="panel"><h2 className="t24">Waiting for you</h2>{tasks.length ? <Todo items={tasks} /> : <p className="all-done"><Icon of="done" />Nothing. Everything is done.</p>}</section>
      <section className="panel"><h2 className="t24">Today</h2><Sum big items={[["Sales", rupees(r.sales_paise)], ["New orders", r.orders], ["Delivered", r.delivered]]} /></section>
      <section className="panel">
        <div className="panel-top"><h2 className="t24">Sales in the last 7 days</h2><LinkButton to="/staff/sales">See reports</LinkButton></div>
        <Bars values bars={week.map((d) => ({ key: d.day, label: d.day === today ? "Today" : day(noon(d.day)).slice(0, 3), tip: rupees(d.sales_paise), value: d.sales_paise, on: d.day === today }))} />
        <table className="sr"><caption>Sales in the last 7 days</caption><tbody>{week.map((d) => <tr key={d.day}><th scope="row">{day(noon(d.day))}</th><td>{rupees(d.sales_paise)}</td></tr>)}</tbody></table>
      </section>
    </>
  );
}
