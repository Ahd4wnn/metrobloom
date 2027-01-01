import { useRevalidator } from "react-router";
import { load } from "../lib/load.server";
import { send, useAction } from "../lib/send";
import type { Me, Shop } from "../lib/types";
import { count, phone } from "../lib/words";
import { Button, Head, LinkButton, Trouble } from "../ui";
import type { Route } from "./+types/people";

export type Person = Me & { active: boolean };
export const JOB = { manager: "Staff", rider: "Delivery" } as Record<Me["role"], string>;
export const meta = () => [{ title: "People | MetroBloom" }, { name: "robots", content: "noindex" }];
export async function loader({ request }: Route.LoaderArgs) {
  const [people, shops, blocked] = await Promise.all([load<Person[]>(request, "/staff"), load<Shop[]>(request, "/shops"), load<{ id: number; name: string | null; phone: string; refusals: number }[]>(request, "/customers/blocked")]);
  return { people, blocked, shops: Object.fromEntries(shops.map((s) => [s.id, s.name])) };
}

export default function People({ loaderData: { people, blocked, shops } }: Route.ComponentProps) {
  const { run, busy, problem } = useAction(), fresh = useRevalidator();
  return (
    <>
      <Head title="People" note="Everyone who works for you. They log in with their phone number, without a password."><LinkButton to="/staff/people/new" kind="primary">Add person</LinkButton></Head>
      <section className="panel" aria-label="People who work here">
        {people.length === 0 ? <p className="empty">Nobody works here yet.</p> : (
          <table className="stack"><thead><tr><th>Name</th><th>Job</th><th>Phone</th><th>Shop</th><th className="r"><span className="sr">Action</span></th></tr></thead>
            <tbody>{people.map((p) => <tr key={p.id}><td className="b">{p.name}</td><td>{p.active ? JOB[p.role] : "Left"}</td><td className="num">{phone(p.phone)}</td><td>{shops[p.shop_id!]}</td><td className="r act-cell"><LinkButton to={`/staff/people/${p.id}`} aria-label={`Edit ${p.name}`}>Edit</LinkButton></td></tr>)}</tbody></table>
        )}
      </section>
      <section className="panel">
        <h2 className="t24">Customers who must pay online</h2>
        <Trouble of={problem} />
        {blocked.length === 0 ? <p className="muted">None. A customer who refuses cash orders at the door is listed here.</p> : (
          <table className="stack"><thead><tr><th>Name</th><th>Phone</th><th>Why</th><th className="r"><span className="sr">Action</span></th></tr></thead>
            <tbody>{blocked.map((b) => <tr key={b.id}><td className="b">{b.name ?? "No name"}</td><td className="num">{phone(b.phone)}</td><td>Refused {count(b.refusals, "order")}</td><td className="r act-cell"><Button busy={busy} aria-label={`Allow cash for ${b.name ?? phone(b.phone)}`} onClick={() => run(async () => { await send("POST", `/customers/${b.id}/allow-cash`); await fresh.revalidate(); })}>Allow cash</Button></td></tr>)}</tbody></table>
        )}
      </section>
    </>
  );
}
