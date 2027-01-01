import { Form, useSubmit } from "react-router";
import { load } from "../lib/load.server";
import { query } from "../lib/query";
import type { Plants, StaffCategory, StaffPlant } from "../lib/types";
import { count, photo } from "../lib/words";
import { Head, LinkButton, Price } from "../ui";
import { CatalogTabs, useMe } from "./frame";
import type { Route } from "./+types/products";

export const meta = () => [{ title: "Products | MetroBloom" }, { name: "robots", content: "noindex" }];
export async function loader({ request }: Route.LoaderArgs) {
  const at = new URL(request.url).searchParams, q = at.get("q") ?? "", category = at.get("category") ?? "", page = Number(at.get("page")) || 1;
  const [found, categories] = await Promise.all([load<Plants<StaffPlant>>(request, `/staff/plants?${query({ q, category, page })}`), load<StaffCategory[]>(request, "/staff/categories")]);
  const link = (n: number) => `?${query({ q, category, page: n })}`;
  return { ...found, categories, q, category, before: page > 1 ? link(page - 1) : null, after: page * found.page_size < found.total ? link(page + 1) : null };
}

export default function Products({ loaderData: { plants, categories, q, category, before, after } }: Route.ComponentProps) {
  const me = useMe(), submit = useSubmit();
  const state = (p: StaffPlant) => {
    if (!p.active) return "Hidden"; if (me.role === "owner") return "On sale";
    const has = p.sizes.filter((s) => s.active).map((s) => s.available ?? 0), n = has.reduce((a, b) => a + b, 0);
    return n ? `${n} in stock` : "Sold out";
  };
  return (
    <>
      <Head title="Products" note="Every plant you sell. A change here shows in every shop."><LinkButton to="/staff/products/upload">Upload from Excel</LinkButton><LinkButton to="/staff/products/new" kind="primary">Add product</LinkButton></Head>
      <CatalogTabs at="Products" />
      <Form className="tools" onChange={(e) => submit(e.currentTarget, { replace: true })}>
        <div className="field" data-ui="field"><label htmlFor="q">Find a product</label><input id="q" name="q" type="search" defaultValue={q} maxLength={60} /></div>
        <div className="field" data-ui="field"><label htmlFor="category">Category</label><select id="category" name="category" defaultValue={category}><option value="">All categories</option>{categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
      </Form>
      {plants.length === 0 ? <p className="empty">No product matches. Try another name or category.</p> : (
        <div className="panel"><table className="stack stack-products">
          <thead><tr><th>Product</th><th>Categories</th><th>Sizes</th><th className="r">Price</th><th className="r">{me.role === "owner" ? "Customers" : "Your stock"}</th><th className="r"><span className="sr">Action</span></th></tr></thead>
          <tbody>{plants.map((p) => {
            const sizes = p.sizes.filter((s) => s.active), say = state(p);
            return (
              <tr key={p.id}>
                <td className="b"><span className="thing">{p.photos[0] ? <img src={photo(p.photos[0])} alt="" /> : <span className="no-photo" />}{p.name}</span></td>
                <td>{p.categories.length > 2 ? `${p.categories[0].name} and ${p.categories.length - 1} more` : p.categories.map((c) => c.name).join(", ") || "None"}</td>
                <td>{count(sizes.length, "size")}</td>
                <td className="r">{sizes.length > 1 && "from "}{sizes.length ? <Price paise={Math.min(...sizes.map((s) => s.price_paise))} /> : "No price"}</td>
                <td className={`r ${say === "Sold out" || say === "Hidden" ? "b" : ""}`}>{say}</td>
                <td className="r act-cell"><LinkButton to={`/staff/products/${p.id}`} aria-label={`Edit ${p.name}`}>Edit</LinkButton></td>
              </tr>
            );
          })}</tbody>
        </table></div>
      )}
      {(before || after) && <div className="pair pages">{before ? <LinkButton to={before}>Previous</LinkButton> : <span />}{after ? <LinkButton to={after}>Next</LinkButton> : <span />}</div>}
    </>
  );
}
