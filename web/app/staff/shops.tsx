import { load } from "../lib/load.server";
import type { Shop } from "../lib/types";
import { count } from "../lib/words";
import { Head, LinkButton } from "../ui";
import type { Route } from "./+types/shops";

export const meta = () => [{ title: "Shops | MetroBloom" }, { name: "robots", content: "noindex" }];
export const loader = async ({ request }: Route.LoaderArgs) => ({ shops: await load<Shop[]>(request, "/shops") });

export default function Shops({ loaderData: { shops } }: Route.ComponentProps) {
  return (
    <>
      <Head title="Shops" note="Each shop gets the orders from its own pincodes."><LinkButton to="/staff/shops/new" kind="primary">Add shop</LinkButton></Head>
      {shops.length === 0 ? <p className="empty">Add your first shop to start selling.</p> : (
        <div className="panel"><table className="stack stack-cats"><thead><tr><th>Shop</th><th>City</th><th>Delivers to</th><th className="r">Customers</th><th className="r"><span className="sr">Action</span></th></tr></thead>
          <tbody>{shops.map((s) => <tr key={s.id}><td className="b">{s.name}</td><td>{s.city}</td><td>{count(s.pincodes.length, "pincode")}</td><td className="r"><span className="unit">Customers: </span>{s.active ? "Can order" : "Closed"}</td><td className="r act-cell"><LinkButton to={`/staff/shops/${s.id}`} aria-label={`Edit ${s.name}`}>Edit</LinkButton></td></tr>)}</tbody></table></div>
      )}
    </>
  );
}
