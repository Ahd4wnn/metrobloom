import { useNavigate } from "react-router";
import { load } from "../lib/load.server";
import { send, useAction } from "../lib/send";
import type { StaffCategory } from "../lib/types";
import { count } from "../lib/words";
import { Button, Field, Head, LinkButton } from "../ui";
import { CatalogTabs } from "./frame";
import type { Route } from "./+types/categories";

export const PLACE = ["1st", "2nd", "3rd", "4th", "5th"];
export const meta = () => [{ title: "Categories | MetroBloom" }, { name: "robots", content: "noindex" }];
export const loader = async ({ request }: Route.LoaderArgs) => ({ rows: await load<StaffCategory[]>(request, "/staff/categories") });

export default function Categories({ loaderData: { rows } }: Route.ComponentProps) {
  const { run, busy, problem, clear } = useAction(), navigate = useNavigate();
  return (
    <>
      <Head title="Categories" note="Groups that help customers find a plant, such as Fruit trees." />
      <CatalogTabs at="Categories" />
      <form className="panel tools tools-2" onSubmit={(e) => { e.preventDefault(); const name = new FormData(e.currentTarget).get("name"); run(async () => { const c = await send<StaffCategory>("POST", "/categories", { name }); navigate(`/staff/categories/${c.id}`); }); }}>
        <Field label="New category" name="name" required maxLength={40} onChange={clear} /><Button kind="primary" type="submit" busy={busy}>Add category</Button>{problem && <p className="field-error" role="alert">{problem.message}</p>}
      </form>
      <div className="panel"><table className="stack stack-cats">
        <thead><tr><th>Category</th><th>Products</th><th>Tile on the home page</th><th className="r">Customers</th><th className="r"><span className="sr">Action</span></th></tr></thead>
        <tbody>{rows.map((c) => <tr key={c.id}><td className="b">{c.name}</td><td className="num">{count(c.plants, "product")}</td><td>{c.home_tile ? <>{PLACE[c.home_tile - 1]}<span className="unit"> on the home page</span></> : "Not on the home page"}</td><td className="r"><span className="unit">Customers: </span>{c.visible ? "Can see it" : "Hidden"}</td><td className="r act-cell"><LinkButton to={`/staff/categories/${c.id}`} aria-label={`Edit ${c.name}`}>Edit</LinkButton></td></tr>)}</tbody>
      </table></div>
    </>
  );
}
