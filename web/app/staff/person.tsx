import { data, useNavigate } from "react-router";
import { load } from "../lib/load.server";
import { send, useAction } from "../lib/send";
import type { Shop } from "../lib/types";
import { phone } from "../lib/words";
import { Button, Field, Head, Select, Trouble } from "../ui";
import { JOB, type Person } from "./people";
import type { Route } from "./+types/person";

export const meta = ({ loaderData }: Route.MetaArgs) => [{ title: `${loaderData?.person?.name ?? "New person"} | MetroBloom` }, { name: "robots", content: "noindex" }];
export async function loader({ request, params }: Route.LoaderArgs) {
  const [people, shops] = await Promise.all([load<Person[]>(request, "/staff"), load<Shop[]>(request, "/shops")]), person = people.find((p) => String(p.id) === params.id) ?? null;
  if (!person && params.id !== "new") throw data("", { status: 404 });
  return { person, shops };
}

export default function Page({ loaderData: { person: p, shops } }: Route.ComponentProps) {
  const { run, busy, problem, clear } = useAction(), navigate = useNavigate();
  return (
    <div className="column-form">
      <Head title={p?.name ?? "New person"} back={["People", "/staff/people"]} note={p ? `${JOB[p.role]}, ${phone(p.phone)}` : "They can log in as soon as you add them."} />
      <form className="panel ask" onChange={clear} onSubmit={(e) => {
        e.preventDefault(); const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>, same = { name: f.name, shop_id: Number(f.shop) };
        run(async () => { await (p ? send("PATCH", `/staff/${p.id}`, { ...same, active: f.active === "yes" }) : send("POST", "/staff", { ...same, phone: f.phone, role: f.role })); navigate("/staff/people"); });
      }}>
        <Field label="Name" name="name" defaultValue={p?.name ?? ""} required maxLength={60} />
        {!p && <><Field label="Phone number" name="phone" type="tel" inputMode="numeric" required maxLength={20} /><Select label="Job" name="role" hint="A shop can have as many staff and delivery people as you like."><option value="manager">Shop staff</option><option value="rider">Delivery person</option></Select></>}
        <Select label="Shop" name="shop" defaultValue={p?.shop_id ?? undefined}>{shops.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select>
        {p && <Select label="Works here" name="active" defaultValue={p.active ? "yes" : "no"} hint="If you choose No, they are logged out at once."><option value="yes">Yes</option><option value="no">No, they left</option></Select>}
        <Trouble of={problem} />
        <Button kind="primary" type="submit" busy={busy} disabled={!shops.length}>{p ? "Save" : "Add person"}</Button>
      </form>
    </div>
  );
}
