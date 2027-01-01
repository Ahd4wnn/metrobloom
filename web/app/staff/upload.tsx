import { useState } from "react";
import { Link } from "react-router";
import { send, useAction } from "../lib/send";
import { count } from "../lib/words";
import { Button, Head, Price, Trouble } from "../ui";
import { useMe } from "./frame";

type Answer = {
  products: { name: string; categories: string[]; sizes: { label: string; height_cm: number; price_paise: number; stock: number }[] }[];
  already: string[]; problems: { row: number; column: string; message: string }[]; added: { id: number; name: string }[];
};
export const meta = () => [{ title: "Upload products | MetroBloom" }, { name: "robots", content: "noindex" }];

export default function Upload() {
  const me = useMe(), [file, setFile] = useState<File | null>(null), [a, setA] = useState<Answer | null>(null), { run, busy, problem } = useAction();
  const go = (f: File, save: boolean) => run(async () => { const body = new FormData(); body.set("file", f); body.set("save", String(save)); setA(await send<Answer>("POST", "/catalog/upload", body)); });
  const ready = a && !a.problems.length && !a.added.length && a.products.length > 0;
  return (
    <>
      <Head title="Upload products" back={["Products", "/staff/products"]} note="Add many products at once from an Excel file." />
      <p className="sr" role="status">{a?.added.length ? `${count(a.added.length, "product")} added` : ready ? `${count(a.products.length, "new product")} to check` : ""}</p>
      {a && a.added.length > 0 ? (
        <section className="panel">
          <h2 className="t24">{count(a.added.length, "product")} added</h2>
          <p className="muted">Customers cannot see them yet. Add a photo to each one, then show it in the shop.</p>
          <table><thead><tr><th>Product</th><th className="r"><span className="sr">Action</span></th></tr></thead><tbody>{a.added.map((p) => <tr key={p.id}><td className="b">{p.name}</td><td className="r"><Link className="link" to={`/staff/products/${p.id}`} aria-label={`Add a photo to ${p.name}`}>Add a photo</Link></td></tr>)}</tbody></table>
        </section>
      ) : (
        <>
          <section className="panel panel-top"><div><h2 className="t24">1. Get the template</h2><p className="muted">Fill in one row for each size. The file has an example and lists to choose from.</p></div><a className="btn btn-quiet" data-ui="button" href="/api/v1/catalog/template.xlsx" download><span>Download template</span></a></section>
          <section className="panel">
            <h2 className="t24">2. Upload your file</h2>
            <label className="drop drop-s" data-ui="drop"><input type="file" accept=".xlsx" disabled={busy} onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) { setFile(f); setA(null); go(f, false); } }} /><span className="b">{busy ? "Reading" : file ? file.name : "Choose the Excel file"}</span><span className="muted">{file ? "Press to choose another file" : "You see everything before it is saved"}</span></label>
            <Trouble of={problem} />
          </section>
        </>
      )}
      {a && a.problems.length > 0 && <section className="panel" role="alert">
        <h2 className="t24">{count(a.problems.length, "thing")} to correct</h2>
        <p className="muted">Nothing was added. Correct these in Excel, save the file and choose it again.</p>
        <table><thead><tr><th>Row</th><th>Column</th><th>What to do</th></tr></thead><tbody>{a.problems.map((p, i) => <tr key={i}><td className="b">{p.row}</td><td>{p.column}</td><td>{p.message}</td></tr>)}</tbody></table>
      </section>}
      {ready && <section className="panel">
        <h2 className="t24">3. Check {count(a.products.length, "new product")}</h2>
        <table><thead><tr><th>Product</th><th>Size</th>{me.shop_id && <th className="r">Stock</th>}<th className="r">Price</th></tr></thead><tbody>{a.products.flatMap((p) => p.sizes.map((s, i) => <tr key={`${p.name}-${s.label}`}><td>{i === 0 && <><span className="b">{p.name}</span>{p.categories.length > 0 && <span className="muted">, {p.categories.join(", ")}</span>}</>}</td><td>{s.label}, {s.height_cm} cm</td>{me.shop_id && <td className="r">{s.stock}</td>}<td className="r"><Price paise={s.price_paise} /></td></tr>))}</tbody></table>
        <Button kind="primary" busy={busy} onClick={() => go(file!, true)}>Add {count(a.products.length, "product")}</Button>
      </section>}
      {a && a.already.length > 0 && !a.added.length && <section className="panel"><h2 className="t20">Already in the shop</h2><p className="muted">These stay as they are: {a.already.join(", ")}.</p></section>}
    </>
  );
}
