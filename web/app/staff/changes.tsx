import { load } from "../lib/load.server";
import { rupees } from "../lib/money";
import { date, time } from "../lib/words";
import { Head, LinkButton } from "../ui";
import { CatalogTabs } from "./frame";
import type { Route } from "./+types/changes";

type Change = { id: number; at: string; who: string | null; action: string; detail: Record<string, any> };
export const meta = () => [{ title: "Changes | MetroBloom" }, { name: "robots", content: "noindex" }];
export async function loader({ request }: Route.LoaderArgs) {
  const page = Math.max(1, Number(new URL(request.url).searchParams.get("page")) || 1);
  return { page, ...(await load<{ changes: Change[]; more: boolean }>(request, `/catalog/changes?page=${page}`)) };
}
const FIELD: Record<string, string> = { name: "name", fact: "short fact", arrives: "how it arrives", description: "description", light: "light", water: "water", difficulty: "care", pet_safe: "pet safety", places: "places", tax_rate_bp: "GST", photos: "photos", categories: "categories", intro: "introduction", home_tile: "place on the home page" };
function size(s: Record<string, any>) {
  if (s.added) return `added size ${s.added} for ${rupees(s.price)}`;
  const out = [s.price_paise && `price of ${s.size} from ${rupees(s.price_paise[0])} to ${rupees(s.price_paise[1])}`, s.height_cm && `height of ${s.size} from ${s.height_cm[0]} to ${s.height_cm[1]} cm`, s.label && `size ${s.label[0]} is now called ${s.label[1]}`, s.active && (s.active[1] ? `brought back size ${s.size}` : `removed size ${s.size}`)];
  return out.filter(Boolean).join(", ");
}
export function say({ action, detail: d }: Pick<Change, "action" | "detail">) {
  if (action === "stock_changed") return `${d.name}: ${d.available[0]} to ${d.available[1]} in stock`;
  if (action.endsWith("_added")) return `${d.name}: ${action === "photo_added" ? "added a photo" : action === "category_added" ? "new category" : "new product"}`;
  const c = d.changes ?? {}, shown = c.active ?? c.visible;
  return `${d.name}: ${[shown && (shown[1] ? "shown to customers" : "hidden from customers"), ...(c.sizes ?? []).map(size), ...Object.keys(c).filter((k) => FIELD[k]).map((k) => `changed ${FIELD[k]}`)].filter(Boolean).join(", ") || "changed"}`;
}

export default function Changes({ loaderData: { changes, more, page } }: Route.ComponentProps) {
  return (
    <>
      <Head title="Changes" note="Who changed a product, category or stock number, and when." />
      <CatalogTabs at="Changes" />
      {changes.length === 0 ? <p className="empty">Nothing has changed yet.</p> : (
        <div className="panel"><table className="stack stack-log"><thead><tr><th>Who</th><th>When</th><th>What</th></tr></thead><tbody>{changes.map((c) => <tr key={c.id}><td className="b">{c.who ?? "MetroBloom"}</td><td>{date(c.at)}, {time(c.at)}</td><td className="long">{say(c)}</td></tr>)}</tbody></table></div>
      )}
      {(page > 1 || more) && <div className="pair pages">{page > 1 ? <LinkButton to={`?page=${page - 1}`}>Newer</LinkButton> : <span />}{more ? <LinkButton to={`?page=${page + 1}`}>Older</LinkButton> : <span />}</div>}
    </>
  );
}
