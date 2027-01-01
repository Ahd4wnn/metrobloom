import { useState } from "react";
import { redirect, useNavigate, useRevalidator } from "react-router";
import { load } from "../lib/load.server";
import { send, useAction } from "../lib/send";
import type { Address, Me } from "../lib/types";
import { phone } from "../lib/words";
import { Button, Field, ShopFrame, Trouble } from "../ui";
import { AddressFields } from "./checkout";
import type { Route } from "./+types/account";

export const meta = () => [{ title: "Your account | MetroBloom" }, { name: "robots", content: "noindex" }];
export async function loader({ request }: Route.LoaderArgs) {
  const me = await load<Me>(request, "/me");
  if (me.role !== "customer") throw redirect("/staff");
  return { me, addresses: await load<Address[]>(request, "/addresses") };
}

export default function Account({ loaderData: { me, addresses } }: Route.ComponentProps) {
  const name = useAction(), place = useAction(), end = useAction(), fresh = useRevalidator(), navigate = useNavigate();
  const [saved, setSaved] = useState(false), [adding, setAdding] = useState(false), [sure, setSure] = useState(false);
  return (
    <ShopFrame>
      <div className="column">
        <h1 className="t56">Your account</h1>
        <form className="gate" onChange={() => setSaved(false)} onSubmit={(e) => { e.preventDefault(); const f = new FormData(e.currentTarget); name.run(async () => { await send("PATCH", "/me", { name: f.get("name") }); setSaved(true); }); }}>
          <Field label="Name" name="name" defaultValue={me.name ?? ""} autoComplete="name" maxLength={60} required error={name.problem?.message} />
          <Button kind="primary" type="submit" busy={name.busy}>Save name</Button>
          <p className="muted" role="status">{saved ? "Saved." : `You log in with ${phone(me.phone)}.`}</p>
        </form>
        <section className="section">
          <h2 className="t24">Addresses</h2>
          {addresses.length > 0 && <ul className="lines lines-text">
            {addresses.map((a) => <li key={a.id}><div><p className="b">{a.name}, {phone(a.phone)}</p><p className="muted">{a.line1}, {a.line2}, {a.pincode}</p></div><Button aria-label={`Remove ${a.line1}`} onClick={() => place.run(async () => { await send("DELETE", `/addresses/${a.id}`); await fresh.revalidate(); })}>Remove</Button></li>)}
          </ul>}
          {adding ? <form onSubmit={(e) => { e.preventDefault(); const f = Object.fromEntries(new FormData(e.currentTarget)); place.run(async () => { await send("POST", "/addresses", f); setAdding(false); await fresh.revalidate(); }); }}>
            <AddressFields errors={place.problem?.extra.fields ?? {}} />
            <div className="act-pair act"><Button onClick={() => setAdding(false)}>Not now</Button><Button type="submit" busy={place.busy}>Save address</Button></div>
          </form> : <div className="act"><Button onClick={() => setAdding(true)}>Add an address</Button></div>}
          <Trouble of={place.problem} />
        </section>
        <section className="section">
          <h2 className="t24">Leaving?</h2>
          <p>Deleting your account removes your name, phone and addresses. It works once your open orders are finished.</p>
          <Trouble of={end.problem} />
          {sure ? <div className="act act-pair"><Button onClick={() => setSure(false)}>Keep it</Button><Button kind="danger" busy={end.busy} onClick={() => end.run(async () => { await send("DELETE", "/me"); navigate("/"); })}>Delete for good</Button></div>
            : <div className="act act-pair"><Button busy={end.busy} onClick={() => end.run(async () => { await send("POST", "/auth/logout"); navigate("/"); })}>Log out</Button><Button kind="danger" onClick={() => setSure(true)}>Delete account</Button></div>}
        </section>
      </div>
    </ShopFrame>
  );
}
