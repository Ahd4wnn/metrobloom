import { useState } from "react";
import { load } from "../lib/load.server";
import { send, useAction } from "../lib/send";
import type { Info } from "../lib/types";
import { Button, Field, Head, Trouble } from "../ui";
import { paise } from "./act";
import type { Route } from "./+types/settings";

type Settings = Info & { gstin: string | null };
export const meta = () => [{ title: "Settings | MetroBloom" }, { name: "robots", content: "noindex" }];
export const loader = ({ request }: Route.LoaderArgs) => load<Settings>(request, "/settings");

export default function Page({ loaderData: s }: Route.ComponentProps) {
  const { run, busy, problem, clear } = useAction(), [saved, setSaved] = useState(false), gst = problem?.extra.fields?.gstin;
  return (
    <div className="column-form">
      <Head title="Settings" note="For every shop. New orders use them at once." />
      <form className="panel ask" onChange={() => { clear(); setSaved(false); }} onSubmit={(e) => {
        e.preventDefault(); const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;
        run(async () => { await send("PUT", "/settings", { cod_limit_paise: paise(f.cod), delivery_fee_paise: paise(f.fee), free_delivery_from_paise: f.free ? paise(f.free) : null, gstin: f.gstin || null }); setSaved(true); });
      }}>
        <Field label="Delivery fee, ₹" name="fee" type="number" min={0} max={10000} step="0.01" required defaultValue={s.delivery_fee_paise / 100} />
        <Field label="Free delivery from, ₹ (empty for never)" name="free" type="number" min={0} max={1000000} step="0.01" defaultValue={s.free_delivery_from_paise === null ? "" : s.free_delivery_from_paise / 100} />
        <Field label="Largest order paid in cash, ₹" name="cod" type="number" min={0} max={50000} step="0.01" required defaultValue={s.cod_limit_paise / 100} />
        <Field label="GST number (when you have one)" name="gstin" maxLength={15} autoCapitalize="characters" defaultValue={s.gstin ?? ""} error={gst} />
        {!gst && <Trouble of={problem} />}
        <Button kind="primary" type="submit" busy={busy}>Save settings</Button>
        {saved && <p className="muted note" role="status">Saved.</p>}
      </form>
    </div>
  );
}
